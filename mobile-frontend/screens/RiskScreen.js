import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, View } from "react-native";
import { Text, useTheme } from "react-native-paper";
import { useSelector } from "react-redux";
import { researchService } from "../services/researchService";
import { drawdownOrNA, formatCurrency, numOrNA } from "../utils/format";

// Risk Management: the mobile twin of web-frontend/src/pages/RiskManagement.tsx.
// Overview (eight measured metrics and the risk-profile scores), Stress Tests
// and the asset Correlation matrix. Anything the backend could not measure
// comes back as null and is shown as N/A.

const pctOrNA = (v) => (v == null ? "N/A" : `${Number(v).toFixed(2)}%`);
const fracPctOrNA = (v) =>
  v == null ? "N/A" : `${(Number(v) * 100).toFixed(1)}%`;

const TABS = [
  ["overview", "Overview"],
  ["stress", "Stress Tests"],
  ["correlation", "Correlation"],
];

export default function RiskScreen() {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);

  const [tab, setTab] = useState("overview");
  const [metrics, setMetrics] = useState(null);
  const [scenarios, setScenarios] = useState([]);
  const [correlation, setCorrelation] = useState([]);
  const [radar, setRadar] = useState([]);
  const [refreshing, setRefreshing] = useState(false);
  const [loaded, setLoaded] = useState(false);

  const load = useCallback(async () => {
    try {
      const [m, s, c, r] = await Promise.all([
        researchService.getRiskMetrics().catch(() => null),
        researchService.getStressScenarios().catch(() => []),
        researchService.getCorrelationMatrix().catch(() => []),
        researchService.getRiskRadar().catch(() => []),
      ]);
      setMetrics(m);
      setScenarios(Array.isArray(s) ? s : []);
      setCorrelation(Array.isArray(c) ? c : []);
      setRadar(Array.isArray(r) ? r : []);
    } finally {
      setLoaded(true);
    }
  }, []);

  // The portfolio was refreshed (an order filled, a position closed): the
  // risk figures are measured from the holdings, so read them again.
  const portfolioUpdatedAt = useSelector(
    (state) => state.portfolio?.lastUpdated ?? null,
  );
  useEffect(() => {
    load();
  }, [load, portfolioUpdatedAt]);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  }, [load]);

  const metricCards = [
    {
      label: "1-Day VaR (95%)",
      value: pctOrNA(metrics?.var),
      desc: "of NAV",
      tone: "warning",
    },
    {
      label: "CVaR (95%)",
      value: pctOrNA(metrics?.cvar),
      desc: "of NAV",
      tone: "warning",
    },
    {
      label: "Sharpe Ratio",
      value: numOrNA(metrics?.sharpeRatio),
      desc: "annualised",
    },
    {
      label: "Sortino Ratio",
      value: numOrNA(metrics?.sortinoRatio),
      desc: "annualised",
    },
    {
      label: "Max Drawdown",
      value: drawdownOrNA(metrics?.maxDrawdown),
      desc: "past year",
      tone: "negative",
    },
    { label: "Portfolio Beta", value: numOrNA(metrics?.beta), desc: "vs SPY" },
    {
      label: "Correlation",
      value: numOrNA(metrics?.correlation),
      desc: "avg cross-asset",
    },
    {
      label: "Annualised Vol",
      value: fracPctOrNA(metrics?.volatility),
      desc: "realised",
    },
  ];

  const toneColor = (tone) =>
    tone === "negative"
      ? theme.colors.error
      : tone === "warning"
        ? theme.colors.warning
        : theme.colors.onSurface;

  // Only measured scores are drawn.
  const radarRows = radar.filter((d) => d.value != null);
  const assets =
    correlation.length > 0
      ? Object.keys(correlation[0]).filter((k) => k !== "asset")
      : [];

  const heat = (v) => {
    if (v >= 0.8)
      return { bg: `${theme.colors.error}33`, fg: theme.colors.error };
    if (v >= 0.6)
      return { bg: `${theme.colors.warning}33`, fg: theme.colors.warning };
    if (v >= 0.4)
      return {
        bg: theme.colors.surfaceVariant,
        fg: theme.colors.onSurfaceVariant,
      };
    return { bg: `${theme.colors.success}22`, fg: theme.colors.success };
  };

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={onRefresh}
          colors={[theme.colors.primary]}
          tintColor={theme.colors.primary}
        />
      }
    >
      <View style={styles.hero}>
        <Text style={styles.title}>Risk Management</Text>
        <Text style={styles.subtitle}>
          Portfolio risk analytics and stress testing
        </Text>
      </View>

      <View style={styles.tabRow}>
        {TABS.map(([key, label]) => (
          <Text
            key={key}
            onPress={() => setTab(key)}
            accessibilityRole="button"
            style={[styles.tab, tab === key && styles.tabActive]}
          >
            {label}
          </Text>
        ))}
      </View>

      {tab === "overview" && (
        <View style={styles.section}>
          <View style={styles.metricGrid}>
            {metricCards.map((m) => (
              <View key={m.label} style={styles.metricCard}>
                <Text style={styles.metricLabel}>{m.label}</Text>
                <Text
                  style={[styles.metricValue, { color: toneColor(m.tone) }]}
                >
                  {m.value}
                </Text>
                <Text style={styles.metricDesc}>{m.desc}</Text>
              </View>
            ))}
          </View>

          {radarRows.length > 0 && (
            <View style={styles.card}>
              <Text style={styles.cardTitle}>Risk Profile</Text>
              <Text style={styles.cardSub}>
                Risk score per dimension, 0 to 100
              </Text>
              {radarRows.map((d) => (
                <View key={d.metric} style={styles.barRow}>
                  <View style={styles.barLabels}>
                    <Text style={styles.barName}>{d.metric}</Text>
                    <Text style={styles.barValue}>
                      {Math.round(d.value)} / 100
                    </Text>
                  </View>
                  <View style={styles.barTrack}>
                    <View
                      style={[
                        styles.barFill,
                        {
                          backgroundColor: theme.colors.error,
                          width: `${Math.max(0, Math.min(100, d.value))}%`,
                        },
                      ]}
                    />
                  </View>
                </View>
              ))}
            </View>
          )}
          {loaded && !metrics && (
            <Text style={styles.note}>
              Not available: the server could not be reached.
            </Text>
          )}
        </View>
      )}

      {tab === "stress" && (
        <View style={styles.section}>
          <Text style={styles.note}>
            Historical S&P 500 falls applied to your current holdings. Cash is
            unaffected. {scenarios[0]?.basis ? `${scenarios[0].basis}. ` : ""}
            These are past events, not forecasts.
          </Text>
          {loaded && scenarios.length === 0 && (
            <Text style={styles.note}>
              Not available: the server could not be reached.
            </Text>
          )}
          {scenarios.map((s) => (
            <View key={s.name} style={styles.card}>
              <Text style={styles.cardTitle}>{s.name}</Text>
              <Text
                style={[
                  styles.bigValue,
                  {
                    color:
                      s.pnl < 0 ? theme.colors.error : theme.colors.success,
                  },
                ]}
              >
                {s.pnl == null ? "N/A" : formatCurrency(s.pnl)}
              </Text>
              <Text style={styles.cardSub}>
                Portfolio impact:{" "}
                <Text style={{ color: theme.colors.error, fontWeight: "700" }}>
                  {s.portfolioImpact == null
                    ? "N/A"
                    : `${Number(s.portfolioImpact).toFixed(1)}%`}
                </Text>
              </Text>
              {!!s.duration && (
                <Text style={styles.metricDesc}>{s.duration}</Text>
              )}
              {s.name === "Three-sigma down day" && !!s.basis && (
                <Text style={styles.metricDesc}>{s.basis}</Text>
              )}
            </View>
          ))}
        </View>
      )}

      {tab === "correlation" && (
        <View style={styles.section}>
          <View style={styles.card}>
            <Text style={styles.cardTitle}>Asset Correlation Matrix</Text>
            {correlation.length === 0 ? (
              <Text style={styles.note}>
                {loaded
                  ? "Not available: hold at least two positions to measure correlation."
                  : "Loading…"}
              </Text>
            ) : (
              <ScrollView horizontal showsHorizontalScrollIndicator={false}>
                <View>
                  <View style={styles.corrRow}>
                    <View style={styles.corrHead} />
                    {assets.map((a) => (
                      <Text
                        key={a}
                        style={[styles.corrHead, styles.corrHeadText]}
                      >
                        {a}
                      </Text>
                    ))}
                  </View>
                  {correlation.map((row) => (
                    <View key={row.asset} style={styles.corrRow}>
                      <Text style={[styles.corrHead, styles.corrRowName]}>
                        {row.asset}
                      </Text>
                      {assets.map((a) => {
                        const v = Number(row[a]);
                        const c = heat(v);
                        return (
                          <View
                            key={a}
                            style={[styles.corrCell, { backgroundColor: c.bg }]}
                          >
                            <Text style={[styles.corrText, { color: c.fg }]}>
                              {Number.isFinite(v) ? v.toFixed(2) : "N/A"}
                            </Text>
                          </View>
                        );
                      })}
                    </View>
                  ))}
                </View>
              </ScrollView>
            )}
          </View>
        </View>
      )}
    </ScrollView>
  );
}

const createStyles = (theme) =>
  StyleSheet.create({
    barFill: { borderRadius: 4, height: 8 },
    barLabels: { flexDirection: "row", justifyContent: "space-between" },
    barName: { color: theme.colors.onSurface, fontSize: 13 },
    barRow: { marginTop: 12 },
    barTrack: {
      backgroundColor: theme.colors.surfaceVariant,
      borderRadius: 4,
      height: 8,
      marginTop: 6,
      overflow: "hidden",
    },
    barValue: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      fontVariant: ["tabular-nums"],
    },
    bigValue: {
      fontSize: 24,
      fontVariant: ["tabular-nums"],
      fontWeight: "800",
      marginVertical: 6,
    },
    card: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      marginTop: 12,
      padding: 16,
    },
    cardSub: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      marginTop: 2,
    },
    cardTitle: {
      color: theme.colors.onSurface,
      fontSize: 15,
      fontWeight: "700",
    },
    container: { backgroundColor: theme.colors.background, flexGrow: 1 },
    corrCell: {
      alignItems: "center",
      borderRadius: 6,
      height: 38,
      justifyContent: "center",
      margin: 2,
      width: 56,
    },
    corrHead: { justifyContent: "center", margin: 2, width: 56 },
    corrHeadText: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 11,
      fontWeight: "700",
      textAlign: "center",
    },
    corrRow: { alignItems: "center", flexDirection: "row" },
    corrRowName: {
      color: theme.colors.onSurface,
      fontSize: 11,
      fontWeight: "700",
    },
    corrText: {
      fontSize: 12,
      fontVariant: ["tabular-nums"],
      fontWeight: "600",
    },
    hero: {
      backgroundColor: theme.colors.surface,
      borderBottomColor: theme.colors.outlineVariant,
      borderBottomWidth: 1,
      paddingBottom: 18,
      paddingHorizontal: 16,
      paddingTop: 20,
    },
    metricCard: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      marginBottom: 12,
      padding: 14,
      width: "48%",
    },
    metricDesc: {
      color: theme.colors.onSurfaceFaint,
      fontSize: 11,
      marginTop: 4,
    },
    metricGrid: {
      flexDirection: "row",
      flexWrap: "wrap",
      justifyContent: "space-between",
      marginTop: 4,
    },
    metricLabel: { color: theme.colors.onSurfaceVariant, fontSize: 12 },
    metricValue: {
      fontSize: 22,
      fontVariant: ["tabular-nums"],
      fontWeight: "800",
      marginTop: 4,
    },
    note: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      lineHeight: 19,
      marginTop: 12,
    },
    section: { paddingHorizontal: 16, paddingTop: 8 },
    subtitle: { color: theme.colors.onSurfaceVariant, fontSize: 14 },
    tab: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 14,
      fontWeight: "600",
      paddingVertical: 12,
    },
    tabActive: {
      borderBottomColor: theme.colors.primary,
      borderBottomWidth: 2,
      color: theme.colors.primary,
    },
    tabRow: {
      backgroundColor: theme.colors.surface,
      borderBottomColor: theme.colors.outlineVariant,
      borderBottomWidth: 1,
      flexDirection: "row",
      gap: 24,
      paddingHorizontal: 16,
    },
    title: {
      color: theme.colors.onBackground,
      fontSize: 28,
      fontWeight: "800",
      letterSpacing: -0.5,
      marginBottom: 4,
    },
  });
