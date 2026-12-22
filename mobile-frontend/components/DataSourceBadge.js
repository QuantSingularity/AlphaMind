import { useEffect, useState } from "react";
import { StyleSheet, View } from "react-native";
import { Text, useTheme } from "react-native-paper";
import { marketService } from "../services/marketService";
import { describeStatus } from "../services/marketSource";

// Shows which market data provider the backend is using right now (delayed
// Yahoo Finance, end-of-day Polygon, or synthetic demo data). Same badge as
// web-frontend/src/components/DataSourceBadge.tsx.
export default function DataSourceBadge({ style }) {
  const theme = useTheme();
  const [status, setStatus] = useState(null);
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    let active = true;
    marketService
      .getStatus()
      .then((data) => {
        if (!active) return;
        setStatus(data);
        setIsError(false);
      })
      .catch(() => active && setIsError(true));
    return () => {
      active = false;
    };
  }, []);

  const { label, description, tone } = describeStatus(status, isError);
  const dot =
    tone === "brand"
      ? theme.colors.primary
      : tone === "warn"
        ? theme.colors.warning
        : theme.colors.onSurfaceFaint;

  return (
    <View
      accessible
      accessibilityLabel={`Market data source: ${label}. ${description}`}
      style={[
        styles.badge,
        {
          backgroundColor: theme.colors.surface,
          borderColor: theme.colors.outlineVariant,
        },
        style,
      ]}
    >
      <View style={[styles.dot, { backgroundColor: dot }]} />
      <Text style={[styles.label, { color: theme.colors.onSurfaceVariant }]}>
        {label}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: {
    alignItems: "center",
    alignSelf: "flex-start",
    borderRadius: 8,
    borderWidth: 1,
    flexDirection: "row",
    gap: 8,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  dot: { borderRadius: 4, height: 8, width: 8 },
  label: { fontSize: 12 },
});
