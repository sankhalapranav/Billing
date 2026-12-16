// Central application-identity configuration.
//
// The software's own name/subtitle -- shown in the sidebar brand row,
// the header, the login screen, the browser tab title and the
// biometric-lock prompts. This is deliberately separate from any
// business's own shop/company name (Business.name / Settings.shop_name
// on the backend, e.g. "Pushkar Irrigation"), which is per-tenant data,
// never the application's identity. Changing the app's name/subtitle
// for every dealer this app ever ships to starts and ends here.
export const APP_NAME = "Irrigo ERP";
export const APP_SUBTITLE = "Irrigation Business Management System";
