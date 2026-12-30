import { createApp, defineComponent, h, ref } from "vue";
import ElementPlus from "element-plus";
import FcDesigner from "@form-create/designer";
import "element-plus/dist/index.css";
import "@form-create/designer/src/style/index.css";
import "@form-create/designer/src/style/icon.css";

// Frappe's page-specific bridge calls this after frappe.require() resolves.
window.CNFormDesigner = {
  mount(element) {
    const designerRef = ref(null);

    const Root = defineComponent({
      name: "CNFormDesignerRoot",
      setup() {
        return () => h(FcDesigner, { ref: designerRef });
      },
    });

    const app = createApp(Root);
    app.use(ElementPlus);
    app.use(FcDesigner);
    app.use(FcDesigner.formCreate);
    app.mount(element);

    return {
      getRule() {
        if (!designerRef.value) throw new Error("Form designer is not mounted");
        return designerRef.value.getRule();
      },
      setRule(rules) {
        if (!designerRef.value) throw new Error("Form designer is not mounted");
        designerRef.value.setRule(rules);
      },
      unmount() {
        app.unmount();
      },
    };
  },
};
