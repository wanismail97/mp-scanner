// Expo detects the npm workspace and watches the shared packages automatically.
const { getDefaultConfig } = require("expo/metro-config");

module.exports = getDefaultConfig(__dirname);
