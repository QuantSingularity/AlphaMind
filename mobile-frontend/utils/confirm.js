import { Alert, Platform } from "react-native";

// Alert.alert is a no-op on React Native Web, so confirmation dialogs (and the
// actions behind them, like Sign Out) never fire in the browser. Use the
// browser's confirm there and the native Alert on devices.
export function confirmAction({ title, message, confirmLabel, onConfirm }) {
  if (Platform.OS === "web") {
    const globalScope =
      typeof globalThis !== "undefined" ? globalThis : undefined;
    const ok =
      globalScope && typeof globalScope.confirm === "function"
        ? globalScope.confirm(`${title}\n\n${message}`)
        : true;
    if (ok) onConfirm();
    return;
  }
  Alert.alert(title, message, [
    { text: "Cancel", style: "cancel" },
    { text: confirmLabel, onPress: onConfirm, style: "destructive" },
  ]);
}

export default confirmAction;
