app_name = "china_localization"
app_title = "中国本土化"
app_publisher = "Your Organization"
app_description = "China localization extensions for ERPNext"
app_email = "maintainer@example.com"
app_license = "MIT"

# Load the integration bridge only on the dedicated Desk Page, not on every Desk view.
page_js = {
    "cn-form-designer": "public/js/cn_form_designer_page.js",
}

# Run from the app root after adding package.json and committing the pnpm lockfile:
# pnpm install
# Then build with: bench build --apps china_localization
