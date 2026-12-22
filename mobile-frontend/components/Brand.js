import { StyleSheet, View } from "react-native";
import { Text, useTheme } from "react-native-paper";

// AlphaMind mark and wordmark, the same lockup the web header uses
// (web-frontend/src/components/Brand.tsx).
export function LogoMark({ size = 32 }) {
  const theme = useTheme();
  return (
    <View
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      style={{
        alignItems: "center",
        backgroundColor: theme.colors.primary,
        borderRadius: size * 0.24,
        height: size,
        justifyContent: "center",
        width: size,
      }}
    >
      <Text
        style={{
          color: "#ffffff",
          fontSize: size * 0.6,
          fontWeight: "800",
          lineHeight: size * 0.74,
        }}
      >
        α
      </Text>
    </View>
  );
}

export function Wordmark({ size = 20 }) {
  const theme = useTheme();
  return (
    <Text
      style={{
        color: theme.colors.onBackground,
        fontSize: size,
        fontWeight: "800",
        letterSpacing: -0.4,
      }}
    >
      Alpha<Text style={{ color: theme.colors.primary }}>Mind</Text>
    </Text>
  );
}

export default function BrandLockup({ size = 30 }) {
  return (
    <View style={styles.row}>
      <LogoMark size={size} />
      <Wordmark size={Math.round(size * 0.68)} />
    </View>
  );
}

const styles = StyleSheet.create({
  row: { alignItems: "center", flexDirection: "row", gap: 10 },
});
