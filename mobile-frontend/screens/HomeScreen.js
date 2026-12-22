import { Linking, ScrollView, StyleSheet, View } from "react-native";
import { Button, Icon, Text, useTheme } from "react-native-paper";
import { SafeAreaView } from "react-native-safe-area-context";
import { useSelector } from "react-redux";
import BrandLockup from "../components/Brand";
import ThemeToggle from "../components/ThemeToggle";
import {
  BACKTEST_INSTRUMENT,
  BACKTEST_PERIOD,
  BACKTEST_RESULTS,
} from "../constants/backtestResults";

// Public home page: the first screen of the app, signed in or not. It mirrors
// the web Home page (web-frontend/src/pages/Home.tsx): hero, capabilities,
// measured backtests, the AI / ML core and a closing call to action.

const GITHUB_URL = "https://github.com/quantsingularity/AlphaMind";

// Each point carries an honest status, as in the app's feature matrix:
// "Working" runs in the app today, "Research module" is library code you can
// run yourself, "Not connected" needs a provider or a feed that is not set up.
const FEATURES = [
  {
    name: "Alternative Data",
    icon: "satellite-variant",
    description:
      "Research modules for satellite imagery, SEC filings and sentiment. No live data feed is connected yet.",
    points: [
      ["Satellite imagery processing", "Not connected"],
      ["SEC filing parsers", "Not connected"],
      ["Earnings call NLP sentiment analysis", "Not connected"],
      ["Social media sentiment tracking", "Not connected"],
    ],
  },
  {
    name: "Quant Research",
    icon: "chart-timeline-variant",
    description:
      "Machine-learning models and quantitative techniques for strategy research, with backtests on real daily prices.",
    points: [
      ["Machine learning factor models", "Research module"],
      ["Regime switching detection", "Research module"],
      ["Exotic derivatives pricing", "Not connected"],
      ["Advanced portfolio optimization", "Research module"],
    ],
  },
  {
    name: "Execution Engine",
    icon: "flash-outline",
    description:
      "A simulated trading desk at delayed market prices. No broker is connected.",
    points: [
      ["MARKET, LIMIT and STOP paper orders", "Working"],
      ["Fills move cash and positions", "Working"],
      ["Hawkes liquidity research module", "Research module"],
      ["TWAP / VWAP research modules", "Research module"],
    ],
  },
  {
    name: "Risk Management",
    icon: "shield-check-outline",
    description: "Risk measured from a year of daily closes of your holdings.",
    points: [
      ["Historical VaR and CVaR", "Working"],
      ["Extreme scenario stress testing", "Working"],
      ["Sharpe, Sortino, drawdown and beta", "Working"],
      ["Bayesian VaR research module", "Research module"],
    ],
  },
  {
    name: "Portfolio",
    icon: "briefcase-outline",
    description:
      "Track paper holdings and cash. Automated portfolio construction is unavailable.",
    points: [
      ["Mean-variance optimization", "Research module"],
      ["Factor exposure management", "Not connected"],
      ["Constraint-based rebalancing", "Not connected"],
      ["Correlation-aware allocation", "Not connected"],
    ],
  },
];

const AI_POINTS = [
  ["Transformer return forecaster", "Working"],
  ["Reinforcement learning (DDPG) portfolio optimization", "Working"],
  ["Generative market simulation", "Research module"],
  ["Attention-based time series analysis", "Research module"],
];

const pct = (v, signed = false) =>
  `${signed && v > 0 ? "+" : ""}${(v * 100).toFixed(1)}%`;

// Real momentum backtest on SPY (constants/backtestResults.js).
const momentum = BACKTEST_RESULTS.find((r) => r.strategy === "Momentum");
const STATS = [
  { label: "Momentum Sharpe", value: momentum.sharpeRatio.toFixed(2) },
  { label: "Max drawdown", value: `-${pct(momentum.maxDrawdown)}` },
  {
    label: `${BACKTEST_INSTRUMENT} return`,
    value: pct(momentum.totalReturn, true),
  },
];

// Working / Research module / Not connected, coloured so the difference is
// clear without reading each label.
function StatusTag({ status, styles, theme }) {
  const color =
    status === "Working"
      ? theme.colors.success
      : status === "Research module"
        ? theme.colors.primary
        : theme.colors.onSurfaceVariant;
  return (
    <Text style={[styles.statusTag, { backgroundColor: `${color}1f`, color }]}>
      {status}
    </Text>
  );
}

export default function HomeScreen({ navigation }) {
  const theme = useTheme();
  const styles = createStyles(theme);
  const isAuthenticated = useSelector((state) => state.auth.isAuthenticated);
  const user = useSelector((state) => state.auth.user);

  const firstName = user?.name ? user.name.split(" ")[0] : null;

  return (
    <SafeAreaView style={styles.safe} edges={["top", "bottom"]}>
      <View style={styles.topBar}>
        <BrandLockup size={30} />
        <View style={styles.topActions}>
          <ThemeToggle color={theme.colors.onBackground} />
          {isAuthenticated ? (
            <Button
              mode="contained"
              compact
              onPress={() => navigation.navigate("Tabs")}
              testID="open-dashboard-top"
            >
              Dashboard
            </Button>
          ) : (
            <Button
              mode="text"
              compact
              textColor={theme.colors.primary}
              onPress={() => navigation.navigate("Login")}
              testID="sign-in-top"
            >
              Sign in
            </Button>
          )}
        </View>
      </View>

      <ScrollView contentContainerStyle={styles.scroll}>
        {/* Hero */}
        <View style={styles.hero}>
          <Text style={styles.badge}>Quant research · Paper trading</Text>
          <Text style={styles.headline}>
            Where market data becomes{" "}
            <Text style={styles.headlineAccent}>testable strategies</Text>
          </Text>
          <Text style={styles.sub}>
            AlphaMind is a quantitative research and paper-trading platform:
            backtests on real daily prices, machine-learning research modules,
            and a simulated trading desk. No real money, no broker.
          </Text>

          <View style={styles.ctaGroup}>
            {isAuthenticated ? (
              <>
                <Button
                  mode="contained"
                  style={styles.primaryBtn}
                  contentStyle={styles.btnContent}
                  onPress={() => navigation.navigate("Tabs")}
                >
                  {firstName
                    ? `Open dashboard, ${firstName}`
                    : "Open dashboard"}
                </Button>
                <Button
                  mode="outlined"
                  style={styles.outlineBtn}
                  contentStyle={styles.btnContent}
                  textColor={theme.colors.primary}
                  onPress={() => navigation.navigate("Documentation")}
                >
                  Read the docs
                </Button>
              </>
            ) : (
              <>
                <Button
                  mode="contained"
                  style={styles.primaryBtn}
                  contentStyle={styles.btnContent}
                  onPress={() => navigation.navigate("Register")}
                >
                  Get started free
                </Button>
                <Button
                  mode="outlined"
                  style={styles.outlineBtn}
                  contentStyle={styles.btnContent}
                  textColor={theme.colors.primary}
                  onPress={() => navigation.navigate("Login")}
                >
                  Sign in
                </Button>
              </>
            )}
          </View>

          <View style={styles.statsRow}>
            {STATS.map((s) => (
              <View key={s.label} style={styles.statItem}>
                <Text style={styles.statValue}>{s.value}</Text>
                <Text style={styles.statLabel}>{s.label}</Text>
              </View>
            ))}
          </View>
        </View>

        {/* Capabilities */}
        <View style={styles.section}>
          <Text style={styles.eyebrow}>Capabilities</Text>
          <Text style={styles.sectionTitle}>Five areas, one workspace</Text>
          <Text style={styles.sectionSub}>
            What works today and what is still a research module: see the
            feature matrix in the README.
          </Text>
          <View style={styles.featureGrid}>
            {FEATURES.map((f) => (
              <View key={f.name} style={styles.featureCard}>
                <View style={styles.featureIcon}>
                  <Icon
                    source={f.icon}
                    size={22}
                    color={theme.colors.primary}
                  />
                </View>
                <Text style={styles.featureTitle}>{f.name}</Text>
                <Text style={styles.featureBody}>{f.description}</Text>
                <View style={styles.pointList}>
                  {f.points.map(([point, status]) => (
                    <View key={point} style={styles.pointRow}>
                      <StatusTag
                        status={status}
                        styles={styles}
                        theme={theme}
                      />
                      <Text style={styles.pointText}>{point}</Text>
                    </View>
                  ))}
                </View>
              </View>
            ))}
          </View>
        </View>

        {/* Backtest results */}
        <View style={styles.sectionAlt}>
          <Text style={styles.eyebrow}>Measured, not promised</Text>
          <Text style={styles.sectionTitle}>Backtests on real prices</Text>
          <Text style={styles.sectionSub}>
            {BACKTEST_INSTRUMENT} daily closes from Yahoo Finance,{" "}
            {BACKTEST_PERIOD}. Rule-based strategies with 0.1% commission. Past
            results do not predict future returns.
          </Text>
          <View style={styles.table}>
            <View style={styles.tableHeader}>
              <Text style={[styles.th, styles.colName]}>Strategy</Text>
              <Text style={[styles.th, styles.colNum]}>Return</Text>
              <Text style={[styles.th, styles.colNum]}>Sharpe</Text>
              <Text style={[styles.th, styles.colNum]}>Max DD</Text>
              <Text style={[styles.th, styles.colTrips]}>Trips</Text>
            </View>
            {BACKTEST_RESULTS.map((m, i) => (
              <View
                key={m.strategy}
                style={[
                  styles.tableRow,
                  i === BACKTEST_RESULTS.length - 1 && styles.tableRowLast,
                ]}
              >
                <Text style={[styles.tdName, styles.colName]}>
                  {m.strategy}
                </Text>
                <Text style={[styles.td, styles.colNum]}>
                  {pct(m.totalReturn, true)}
                </Text>
                <Text style={[styles.td, styles.colNum]}>
                  {m.sharpeRatio.toFixed(2)}
                </Text>
                <Text style={[styles.td, styles.colNum]}>
                  -{pct(m.maxDrawdown)}
                </Text>
                <Text style={[styles.td, styles.colTrips]}>
                  {m.completedTrades}
                </Text>
              </View>
            ))}
          </View>
          <Text style={styles.footnote}>
            The RL agent and ML alpha strategies run on real prices in the app,
            but their training is random, so they are not in this reproducible
            table.
          </Text>
          <Button
            mode="outlined"
            style={styles.inlineBtn}
            textColor={theme.colors.primary}
            onPress={() => navigation.navigate("Research")}
          >
            See the research results
          </Button>
        </View>

        {/* AI / ML core */}
        <View style={styles.section}>
          <Text style={styles.eyebrow}>AI / ML core</Text>
          <Text style={styles.sectionTitle}>Models that learn the regime</Text>
          <Text style={styles.sectionSub}>
            Backtests use a transformer or DDPG. Other models are research only.
          </Text>
          <View style={styles.aiList}>
            {AI_POINTS.map(([item, status]) => (
              <View key={item} style={styles.aiRow}>
                <StatusTag status={status} styles={styles} theme={theme} />
                <Text style={styles.aiText}>{item}</Text>
              </View>
            ))}
          </View>
          <Button
            mode="outlined"
            style={styles.inlineBtn}
            textColor={theme.colors.primary}
            onPress={() => navigation.navigate("Documentation")}
          >
            Read the docs
          </Button>
        </View>

        {/* Call to action */}
        <View style={styles.section}>
          <View style={styles.cta}>
            <Text style={styles.ctaTitle}>Put the terminal to work</Text>
            <Text style={styles.ctaBody}>
              Spin up the dashboard, wire your strategies, and start backtesting
              in minutes.
            </Text>
            <Button
              mode="contained"
              style={styles.ctaBtn}
              contentStyle={styles.btnContent}
              onPress={() =>
                navigation.navigate(isAuthenticated ? "Tabs" : "Register")
              }
            >
              {isAuthenticated ? "Open your dashboard" : "Create your account"}
            </Button>
            <Button
              mode="outlined"
              style={styles.ctaBtnGhost}
              contentStyle={styles.btnContent}
              textColor={theme.colors.onBackground}
              onPress={() => Linking.openURL(GITHUB_URL)}
            >
              View on GitHub
            </Button>
          </View>
        </View>

        {/* Footer */}
        <View style={styles.footer}>
          <BrandLockup size={24} />
          <Text style={styles.footerText}>
            Open-source quant research and paper trading: real-price backtests,
            ML research modules, simulated orders. No real money.
          </Text>
          <View style={styles.footerLinks}>
            <Text
              style={styles.footerLink}
              onPress={() => navigation.navigate("Documentation")}
            >
              Docs
            </Text>
            <Text
              style={styles.footerLink}
              onPress={() => navigation.navigate("Research")}
            >
              Research
            </Text>
            <Text
              style={styles.footerLink}
              onPress={() => navigation.navigate("About")}
            >
              About
            </Text>
            <Text
              style={styles.footerLink}
              onPress={() => Linking.openURL(GITHUB_URL)}
            >
              GitHub
            </Text>
          </View>
          <Text style={styles.copyright}>
            © {new Date().getFullYear()} AlphaMind. All rights reserved.
          </Text>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const createStyles = (theme) =>
  StyleSheet.create({
    statusTag: {
      borderRadius: 6,
      fontSize: 10,
      fontWeight: "700",
      minWidth: 96,
      overflow: "hidden",
      paddingHorizontal: 6,
      paddingVertical: 2,
      textAlign: "center",
    },
    aiCheck: {
      alignItems: "center",
      backgroundColor: theme.colors.primaryLight,
      borderRadius: 10,
      height: 20,
      justifyContent: "center",
      marginTop: 1,
      width: 20,
    },
    aiList: { gap: 12, marginTop: 4 },
    aiRow: { alignItems: "flex-start", flexDirection: "row", gap: 12 },
    aiText: {
      color: theme.colors.onSurface,
      flex: 1,
      fontSize: 14,
      lineHeight: 20,
    },
    badge: {
      backgroundColor: theme.colors.primaryLight,
      borderRadius: 999,
      color: theme.colors.primary,
      fontSize: 12,
      fontWeight: "700",
      marginBottom: 18,
      overflow: "hidden",
      paddingHorizontal: 12,
      paddingVertical: 5,
    },
    btnContent: { paddingVertical: 8 },
    colName: { flex: 2.4 },
    colNum: { flex: 1.3 },
    colTrips: { flex: 0.9 },
    copyright: {
      color: theme.colors.onSurfaceFaint,
      fontSize: 12,
      marginTop: 6,
    },
    cta: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 20,
      borderWidth: 1,
      gap: 12,
      padding: 24,
    },
    ctaBody: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 14,
      lineHeight: 20,
    },
    ctaBtn: { borderRadius: 8, marginTop: 4 },
    ctaBtnGhost: { borderColor: theme.colors.outline, borderRadius: 8 },
    ctaGroup: { alignSelf: "stretch", gap: 12 },
    ctaTitle: {
      color: theme.colors.onBackground,
      fontSize: 22,
      fontWeight: "800",
      letterSpacing: -0.3,
    },
    eyebrow: {
      color: theme.colors.primary,
      fontSize: 12,
      fontWeight: "700",
      letterSpacing: 1,
      marginBottom: 6,
      textTransform: "uppercase",
    },
    featureBody: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 14,
      lineHeight: 20,
      marginTop: 6,
    },
    featureCard: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 14,
      borderWidth: 1,
      padding: 18,
    },
    featureGrid: { gap: 12, marginTop: 8 },
    featureIcon: {
      alignItems: "center",
      backgroundColor: theme.colors.primaryLight,
      borderRadius: 12,
      height: 42,
      justifyContent: "center",
      width: 42,
    },
    featureTitle: {
      color: theme.colors.onSurface,
      fontSize: 17,
      fontWeight: "700",
      marginTop: 12,
    },
    footer: {
      alignItems: "flex-start",
      gap: 12,
      paddingHorizontal: 24,
      paddingTop: 12,
    },
    footerLink: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 14,
      paddingVertical: 4,
    },
    footerLinks: { flexDirection: "row", gap: 20 },
    footerText: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      lineHeight: 19,
    },
    footnote: {
      color: theme.colors.onSurfaceFaint,
      fontSize: 12,
      lineHeight: 17,
      marginTop: 12,
    },
    headline: {
      color: theme.colors.onBackground,
      fontSize: 32,
      fontWeight: "800",
      letterSpacing: -0.6,
      lineHeight: 38,
      marginBottom: 14,
      textAlign: "center",
    },
    headlineAccent: { color: theme.colors.primary },
    hero: {
      alignItems: "center",
      paddingBottom: 28,
      paddingHorizontal: 24,
      paddingTop: 24,
    },
    inlineBtn: {
      alignSelf: "flex-start",
      borderColor: theme.colors.outline,
      borderRadius: 8,
      marginTop: 16,
    },
    outlineBtn: { borderColor: theme.colors.primary, borderRadius: 8 },
    pointList: { gap: 8, marginTop: 14 },
    pointRow: { alignItems: "flex-start", flexDirection: "row", gap: 8 },
    pointText: {
      color: theme.colors.onSurfaceVariant,
      flex: 1,
      fontSize: 13,
      lineHeight: 18,
    },
    primaryBtn: { borderRadius: 8 },
    safe: { backgroundColor: theme.colors.background, flex: 1 },
    scroll: { paddingBottom: 40 },
    section: { paddingHorizontal: 24, paddingVertical: 28 },
    sectionAlt: {
      backgroundColor: theme.colors.surface,
      borderBottomColor: theme.colors.outlineVariant,
      borderBottomWidth: 1,
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      paddingHorizontal: 24,
      paddingVertical: 28,
    },
    sectionSub: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 14,
      lineHeight: 20,
      marginBottom: 16,
    },
    sectionTitle: {
      color: theme.colors.onBackground,
      fontSize: 24,
      fontWeight: "800",
      letterSpacing: -0.4,
      marginBottom: 8,
    },
    statItem: { alignItems: "center", flex: 1 },
    statLabel: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      marginTop: 2,
      textAlign: "center",
    },
    statValue: {
      color: theme.colors.onBackground,
      fontSize: 20,
      fontVariant: ["tabular-nums"],
      fontWeight: "800",
    },
    statsRow: {
      alignSelf: "stretch",
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      flexDirection: "row",
      justifyContent: "space-between",
      marginTop: 28,
      paddingTop: 18,
    },
    sub: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 15,
      lineHeight: 22,
      marginBottom: 24,
      textAlign: "center",
    },
    table: {
      backgroundColor: theme.colors.background,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      overflow: "hidden",
    },
    tableHeader: {
      backgroundColor: theme.colors.surfaceVariant,
      flexDirection: "row",
      paddingHorizontal: 12,
      paddingVertical: 10,
    },
    tableRow: {
      alignItems: "center",
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      flexDirection: "row",
      paddingHorizontal: 12,
      paddingVertical: 12,
    },
    tableRowLast: {},
    td: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      fontVariant: ["tabular-nums"],
    },
    tdName: { color: theme.colors.onSurface, fontSize: 13, fontWeight: "600" },
    th: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 11,
      fontWeight: "700",
    },
    topActions: { alignItems: "center", flexDirection: "row" },
    topBar: {
      alignItems: "center",
      flexDirection: "row",
      justifyContent: "space-between",
      paddingHorizontal: 16,
      paddingVertical: 8,
    },
  });
