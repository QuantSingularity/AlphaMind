import { useMemo, useRef, useState } from "react";
import { StyleSheet, View } from "react-native";
import { Defs, LinearGradient, Path, Stop, Svg } from "react-native-svg";
import { Text, useTheme } from "react-native-paper";

let nextId = 0;

// Builds an SVG line path for `values` scaled into (width x height) using the
// shared min/max so a benchmark and a strategy plot on the same scale.
export function buildPath(values, width, height, min, max, pad = 4) {
  if (!values.length || width <= 0) return "";
  const span = max - min || 1;
  const stepX = values.length > 1 ? width / (values.length - 1) : 0;
  return values
    .map((v, i) => {
      const x = values.length > 1 ? i * stepX : width / 2;
      const y = pad + (1 - (v - min) / span) * (height - pad * 2);
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

// Dependency-light area/line chart (react-native-svg only) used for the
// dashboard equity curve and the strategy cards. `values` is an array of
// numbers; `benchmark` is an optional second series drawn as a faint line.
export default function EquityChart({
  values = [],
  benchmark = null,
  height = 120,
  color,
  showRange = false,
  formatValue = (v) => String(Math.round(v)),
  accessibilityLabel = "Equity curve",
}) {
  const theme = useTheme();
  const [width, setWidth] = useState(0);
  const gradientId = useRef(`eq-${nextId++}`).current;
  const stroke = color || theme.colors.primary;

  const geometry = useMemo(() => {
    const all = benchmark ? [...values, ...benchmark] : values;
    if (!values.length || !all.length) return null;
    const min = Math.min(...all);
    const max = Math.max(...all);
    const line = buildPath(values, width, height, min, max);
    const bench = benchmark
      ? buildPath(benchmark, width, height, min, max)
      : "";
    const area = line ? `${line} L${width},${height} L0,${height} Z` : "";
    return { min, max, line, bench, area };
  }, [values, benchmark, width, height]);

  return (
    <View
      style={{ height }}
      onLayout={(e) => setWidth(Math.round(e.nativeEvent.layout.width))}
      accessible
      accessibilityLabel={accessibilityLabel}
    >
      {geometry && width > 0 && (
        <Svg width={width} height={height}>
          <Defs>
            <LinearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <Stop offset="0" stopColor={stroke} stopOpacity="0.28" />
              <Stop offset="1" stopColor={stroke} stopOpacity="0" />
            </LinearGradient>
          </Defs>
          {!!geometry.bench && (
            <Path
              d={geometry.bench}
              stroke={theme.colors.onSurfaceFaint}
              strokeWidth={1.25}
              fill="none"
              opacity={0.7}
            />
          )}
          <Path d={geometry.area} fill={`url(#${gradientId})`} />
          <Path
            d={geometry.line}
            stroke={stroke}
            strokeWidth={2}
            fill="none"
            strokeLinejoin="round"
            strokeLinecap="round"
          />
        </Svg>
      )}
      {showRange && geometry && (
        <View pointerEvents="none" style={styles.range}>
          <Text
            style={[styles.rangeText, { color: theme.colors.onSurfaceFaint }]}
          >
            {formatValue(geometry.max)}
          </Text>
          <Text
            style={[styles.rangeText, { color: theme.colors.onSurfaceFaint }]}
          >
            {formatValue(geometry.min)}
          </Text>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  range: {
    bottom: 0,
    justifyContent: "space-between",
    left: 4,
    position: "absolute",
    top: 0,
  },
  rangeText: { fontSize: 10 },
});
