frappe.pages["scan-work"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: "扫码作业",
		single_column: true,
	});

	const state = { mode: "receipt", lines: [] };
	const $body = $(page.body);
	$body.html(`
		<style>
			.sw-bar{display:flex;gap:8px;flex-wrap:wrap;align-items:end;margin-bottom:12px}
			.sw-bar .form-group{margin:0;min-width:180px}
			#sw-scan{font-size:20px;height:48px}
			.sw-msg{padding:10px 14px;border-radius:6px;margin-bottom:12px;display:none}
			.sw-msg.ok{background:#e6f4ea}.sw-msg.err{background:#fce8e6}
			.sw-table td,.sw-table th{vertical-align:middle}
			.sw-qty{width:90px}
		</style>
		<div class="sw-bar">
			<div class="form-group"><label>作业类型</label>
				<select id="sw-mode" class="form-control">
					<option value="receipt">扫码入库</option>
					<option value="issue">扫码出库</option>
					<option value="transfer">扫码调拨</option>
					<option value="count">扫码盘点</option>
					<option value="pick">生产领料（扫板标签扣库）</option>
					<option value="query">扫码查询</option>
				</select></div>
			<div id="sw-wh"></div>
			<div id="sw-to-wh" style="display:none"></div>
			<div class="form-group" style="flex:1;min-width:260px"><label>扫码（扫码枪/PDA 直接扫，或点摄像头）</label>
				<input id="sw-scan" class="form-control" placeholder="把光标放这里，扫条码…" autocomplete="off"></div>
			<button class="btn btn-default" id="sw-camera">摄像头扫码</button>
		</div>
		<div class="sw-msg" id="sw-msg"></div>
		<table class="table table-bordered sw-table">
			<thead><tr><th>物料</th><th>批次/序列号</th><th style="width:110px">数量</th><th style="width:70px"></th></tr></thead>
			<tbody id="sw-lines"><tr><td colspan="4" class="text-muted">还没有扫码记录</td></tr></tbody>
		</table>
		<div style="display:flex;gap:8px">
			<button class="btn btn-primary" id="sw-draft">生成单据（草稿）</button>
			<button class="btn btn-danger" id="sw-submit">生成并提交</button>
			<button class="btn btn-default" id="sw-clear">清空</button>
		</div>
	`);

	const wh = frappe.ui.form.make_control({
		parent: $body.find("#sw-wh"),
		df: { fieldtype: "Link", options: "Warehouse", label: "仓库", fieldname: "warehouse" },
		render_input: true,
	});
	const to_wh = frappe.ui.form.make_control({
		parent: $body.find("#sw-to-wh"),
		df: { fieldtype: "Link", options: "Warehouse", label: "目标仓库", fieldname: "to_warehouse" },
		render_input: true,
	});

	function beep(ok) {
		try {
			const ctx = new (window.AudioContext || window.webkitAudioContext)();
			const o = ctx.createOscillator();
			o.frequency.value = ok ? 1200 : 300;
			o.connect(ctx.destination);
			o.start();
			o.stop(ctx.currentTime + 0.12);
		} catch (e) { /* 无声设备忽略 */ }
		if (navigator.vibrate) navigator.vibrate(ok ? 60 : [80, 60, 80]);
	}

	function msg(text, ok) {
		$body.find("#sw-msg").text(text).removeClass("ok err").addClass(ok ? "ok" : "err").show();
	}

	function render() {
		const $tb = $body.find("#sw-lines").empty();
		if (!state.lines.length) {
			$tb.html('<tr><td colspan="4" class="text-muted">还没有扫码记录</td></tr>');
			return;
		}
		state.lines.forEach((line, i) => {
			const $tr = $(`<tr>
				<td><b>${frappe.utils.escape_html(line.item_code)}</b>
					${frappe.utils.escape_html(line.item_name || "")}
					<span class="text-muted">${frappe.utils.escape_html(line.stock_uom || "")}</span></td>
				<td>${frappe.utils.escape_html(line.batch_no || line.serial_no || "")}</td>
				<td><input type="number" min="0" step="any" class="form-control sw-qty" value="${line.qty}"></td>
				<td><button class="btn btn-xs btn-default">删除</button></td></tr>`);
			$tr.find(".sw-qty").on("change", (e) => { line.qty = parseFloat(e.target.value) || 0; });
			$tr.find("button").on("click", () => { state.lines.splice(i, 1); render(); focus(); });
			$tb.append($tr);
		});
	}

	function focus() { $body.find("#sw-scan").focus(); }

	function handle(code) {
		code = (code || "").trim();
		if (!code) return;
		frappe.call({
			method: "erpnext_barcode.api.lookup",
			args: { code },
			callback(r) {
				const d = r.message || {};
				if (!d.found) {
					beep(false);
					msg(`没找到条码：${code}。先在物料里维护条码，或到「标签打印」生成。`, false);
					focus();
					return;
				}
				beep(true);
				if (d.type === "board") {
					const info = `${d.item_code} ${d.item_name || ""} 第${d.board_no}/${d.board_count}板 批次${d.batch_no || ""} 厂家${d.manufacturer || ""} 生产${d.production_date} 保质至${d.expiry_date || "-"} 剩余${d.remaining_kg}公斤`;
					if (state.mode !== "pick") { msg(info, true); focus(); return; }
					if (d.fifo && !d.fifo.is_earliest) {
						frappe.msgprint(`先进先出：最早批次是 ${d.fifo.earliest_batch}，剩余 ${d.fifo.earliest_remaining_kg} 公斤（保质期至 ${d.fifo.earliest_expiry || "-"}），必须先领最早批次，这板不能先领。`);
						focus(); return;
					}
					if (d.fifo) info += `【先进先出：本批是最早批次，共剩余 ${d.fifo.earliest_remaining_kg} 公斤】`;
					frappe.prompt(
						[{ fieldname: "qty", label: info + "，领多少公斤", fieldtype: "Float", default: d.remaining_kg }],
						(values) => {
							frappe.call({
								method: "erpnext_barcode.api.pick_board",
								args: { label_code: d.label_code, qty_kg: values.qty, submit: 1 },
								freeze: true,
								callback(r) {
									const res = r.message || {};
									beep(true);
									msg(`已领料扣库 ${res.picked_kg} 公斤，本板剩余 ${res.remaining_kg} 公斤（${res.status}），单据 ${res.stock_entry}`, true);
									focus();
								},
							});
						},
						"生产领料", "确认扣库");
					return;
				}
				if (d.type === "warehouse") {
					wh.set_value(d.warehouse);
					msg(`仓库已切换为 ${d.warehouse}`, true);
					focus();
					return;
				}
				if (state.mode === "query") {
					const stock = (d.stock || []).map((s) => `${s.warehouse}: ${s.actual_qty}`).join("；") || "无库存";
					msg(`${d.item_code} ${d.item_name || ""}（${d.stock_uom || ""}）库存：${stock}`, true);
					focus();
					return;
				}
				const key = (l) => [l.item_code, l.batch_no || "", l.serial_no || ""].join("|");
				const line = {
					item_code: d.item_code, item_name: d.item_name, stock_uom: d.stock_uom,
					batch_no: d.batch_no || "", serial_no: d.serial_no || "", qty: 1,
				};
				const existing = state.lines.find((l) => key(l) === key(line));
				if (existing && !line.serial_no) existing.qty += 1;
				else if (!existing) state.lines.push(line);
				render();
				msg(`已扫：${d.item_code} ${d.item_name || ""}`, true);
				focus();
			},
		});
	}

	$body.find("#sw-mode").on("change", (e) => {
		state.mode = e.target.value;
		$body.find("#sw-to-wh").toggle(state.mode === "transfer");
		focus();
	});
	$body.find("#sw-scan").on("keydown", (e) => {
		if (e.key === "Enter") {
			handle(e.target.value);
			e.target.value = "";
		}
	});
	$body.find("#sw-camera").on("click", () => {
		if (!frappe.ui.Scanner) {
			msg("当前环境不支持摄像头扫码（需要 HTTPS 或 localhost），请用扫码枪/PDA。", false);
			return;
		}
		new frappe.ui.Scanner({
			dialog: true,
			multiple: false,
			on_scan(data) { handle(data.decodedText || data); },
		});
	});
	$body.find("#sw-clear").on("click", () => { state.lines = []; render(); focus(); });

	function create(submit) {
		if (state.mode === "query" || state.mode === "pick") { msg("这个模式扫码即处理，不用生成单据", false); return; }
		if (!state.lines.length) { msg("先扫码", false); return; }
		const warehouse = wh.get_value();
		if (!warehouse) { msg("先选仓库（也可以扫库位标签）", false); return; }
		const method = state.mode === "count"
			? "erpnext_barcode.api.create_stock_reconciliation"
			: "erpnext_barcode.api.create_stock_entry";
		const args = { warehouse, lines: JSON.stringify(state.lines), submit: submit ? 1 : 0 };
		if (state.mode !== "count") {
			args.mode = state.mode;
			args.to_warehouse = to_wh.get_value() || "";
		}
		frappe.call({
			method,
			args,
			freeze: true,
			callback(r) {
				const d = r.message || {};
				beep(true);
				msg(`已生成${d.docstatus === 1 ? "并提交" : "草稿"}：${d.doctype} ${d.name}`, true);
				state.lines = [];
				render();
				frappe.set_route("Form", d.doctype, d.name);
			},
		});
	}
	$body.find("#sw-draft").on("click", () => create(false));
	$body.find("#sw-submit").on("click", () => {
		frappe.confirm("生成并直接提交？提交后库存立即变化。", () => create(true));
	});

	render();
	focus();
};
