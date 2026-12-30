frappe.pages["cn-form-designer"].on_page_load = async function (wrapper) {
  const page = frappe.ui.make_app_page({
    parent: wrapper,
    title: __("业务表单设计器"),
    single_column: true,
  });

  const host = document.createElement("div");
  host.id = "cn-form-designer-root";
  host.style.minHeight = "75vh";
  page.main[0].appendChild(host);

  await frappe.require("assets/china_localization/js/form_designer.bundle.js");
  const designer = window.CNFormDesigner.mount(host);

  page.add_inner_button(__("保存草稿"), () => {
    frappe.prompt(
      [{ fieldname: "title", fieldtype: "Data", label: __("模板名称"), reqd: 1 }],
      async (values) => {
        const rules = designer.getRule();
        await frappe.call({
          method: "china_localization.api.form_template.save_draft",
          args: {
            title: values.title,
            rules_json: JSON.stringify(rules),
          },
        });
        frappe.show_alert({ message: __("草稿已保存"), indicator: "green" });
      },
      __("保存表单模板"),
      __("保存")
    );
  });

  // The dedicated Page should be role-restricted to approved form designers.
  // Do not add these assets to app_include_js globally.
};
