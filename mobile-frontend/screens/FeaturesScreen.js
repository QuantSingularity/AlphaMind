import { ScrollView, StyleSheet, View } from "react-native";
import { Text, useTheme } from "react-native-paper";

const features = [
  {
    key: "altdata",
    icon: "🛰️",
    title: "Alternative Data Integration",
    tag: "Data",
    tagColor: "#2563EB",
    description:
      "Research modules for satellite imagery, SEC filings and sentiment. No live data feed is connected yet.",
    items: [
      ["Satellite imagery processing", "Not connected"],
      ["SEC filing parsers", "Not connected"],
      ["Earnings call NLP sentiment analysis", "Not connected"],
      ["Social media sentiment tracking", "Not connected"],
    ],
  },
  {
    key: "quant",
    icon: "📊",
    title: "Quantitative Research",
    tag: "Analytics",
    tagColor: "#2563EB",
    description:
      "Machine-learning models and quantitative techniques for strategy research, with backtests on real daily prices.",
    items: [
      ["Machine learning factor models", "Research module"],
      ["Regime switching detection", "Research module"],
      ["Exotic derivatives pricing", "Not connected"],
      ["Advanced portfolio optimization", "Research module"],
    ],
  },
  {
    key: "exec",
    icon: "⚡",
    title: "Paper Trading",
    tag: "Simulation",
    tagColor: "#DC2626",
    description:
      "A simulated trading desk at delayed market prices. No broker is connected.",
    items: [
      ["MARKET, LIMIT and STOP paper orders", "Working"],
      ["Hawkes liquidity research module", "Research module"],
      ["Fills move cash and positions", "Working"],
      ["TWAP / VWAP research modules", "Research module"],
    ],
  },
  {
    key: "risk",
    icon: "🛡️",
    title: "Risk Management",
    tag: "Protection",
    tagColor: "#D97706",
    description: "Risk measured from a year of daily closes of your holdings.",
    items: [
      ["Bayesian VaR research module", "Research module"],
      ["Historical VaR and CVaR", "Working"],
      ["Extreme scenario stress testing", "Working"],
      ["Sharpe, Sortino, drawdown and beta", "Working"],
    ],
  },
  {
    key: "ai",
    icon: "🧠",
    title: "AI/ML Core",
    tag: "Intelligence",
    tagColor: "#7C3AED",
    description:
      "Backtests use a transformer or DDPG. Other models are research only.",
    items: [
      ["Transformer return forecaster", "Working"],
      ["Reinforcement Learning optimization", "Working"],
      ["Generative market simulation", "Research module"],
      ["Attention-based time series analysis", "Research module"],
    ],
  },
  {
    key: "portfolio",
    icon: "💼",
    title: "Portfolio Construction",
    tag: "Optimization",
    tagColor: "#059669",
    description:
      "Track paper holdings and cash. Automated portfolio construction is unavailable.",
    items: [
      ["Mean-variance optimization", "Research module"],
      ["Factor exposure management", "Not connected"],
      ["Constraint-based rebalancing", "Not connected"],
      ["Correlation-aware allocation", "Not connected"],
    ],
  },
];

export default function FeaturesScreen() {
  const theme = useTheme();

  const styles = StyleSheet.create({
    container: {
      flexGrow: 1,
      backgroundColor: theme.colors.background,
    },
    // Header matches web hero section
    header: {
      backgroundColor: theme.colors.surface,
      paddingHorizontal: 16,
      paddingTop: 24,
      paddingBottom: 20,
      borderBottomWidth: 1,
      borderBottomColor: theme.colors.outlineVariant,
    },
    headerTitle: {
      fontSize: 28,
      fontWeight: "800",
      color: theme.colors.onBackground,
      letterSpacing: -0.5,
      marginBottom: 4,
    },
    headerAccent: {
      color: theme.colors.primary,
    },
    headerSubtitle: {
      fontSize: 14,
      color: theme.colors.onSurfaceVariant,
      lineHeight: 20,
    },
    // Grid section
    gridSection: {
      padding: 16,
      paddingTop: 20,
    },
    sectionLabel: {
      fontSize: 11,
      fontWeight: "700",
      color: theme.colors.onSurfaceVariant,
      letterSpacing: 1,
      textTransform: "uppercase",
      marginBottom: 14,
    },
    // Feature card - matches web bg-white rounded-lg shadow-lg p-6
    card: {
      backgroundColor: theme.colors.surface,
      borderRadius: 8,
      borderWidth: 1,
      borderColor: theme.colors.outlineVariant,
      padding: 20,
      marginBottom: 12,
      shadowColor: "#000",
      shadowOffset: { width: 0, height: 2 },
      shadowOpacity: 0.07,
      shadowRadius: 6,
      elevation: 3,
    },
    cardTop: {
      flexDirection: "row",
      justifyContent: "space-between",
      alignItems: "flex-start",
      marginBottom: 10,
    },
    iconText: {
      fontSize: 32,
      marginBottom: 6,
    },
    tag: {
      paddingHorizontal: 10,
      paddingVertical: 3,
      borderRadius: 20,
      alignSelf: "flex-start",
    },
    tagText: {
      fontSize: 11,
      fontWeight: "700",
    },
    cardTitle: {
      fontSize: 16,
      fontWeight: "700",
      color: theme.colors.onSurface,
      marginBottom: 8,
      lineHeight: 22,
    },
    cardDescription: {
      fontSize: 13,
      color: theme.colors.onSurfaceVariant,
      lineHeight: 20,
      marginBottom: 14,
    },
    divider: {
      height: 1,
      backgroundColor: theme.colors.outlineVariant,
      marginBottom: 12,
    },
    itemRow: {
      flexDirection: "row",
      alignItems: "flex-start",
      marginBottom: 6,
    },
    itemCheck: {
      width: "37%",
      fontSize: 13,
      color: theme.colors.primary,
      marginRight: 8,
      marginTop: 1,
      fontWeight: "700",
    },
    itemText: {
      fontSize: 13,
      color: theme.colors.onSurfaceVariant,
      flex: 1,
      lineHeight: 18,
    },
  });

  return (
    <ScrollView contentContainerStyle={styles.container}>
      {/* Header - matches web "Key Features" section heading */}
      <View style={styles.header}>
        <Text style={styles.headerTitle}>
          Key <Text style={styles.headerAccent}>Features</Text>
        </Text>
        <Text style={styles.headerSubtitle}>
          What works today and what is still a research module
        </Text>
      </View>

      <View style={styles.gridSection}>
        <Text style={styles.sectionLabel}>Core Capabilities</Text>

        {features.map((feature) => (
          <View key={feature.key} style={styles.card}>
            <Text style={styles.iconText}>{feature.icon}</Text>

            <View style={styles.cardTop}>
              <Text style={styles.cardTitle}>{feature.title}</Text>
              <View
                style={[
                  styles.tag,
                  { backgroundColor: feature.tagColor + "18" },
                ]}
              >
                <Text style={[styles.tagText, { color: feature.tagColor }]}>
                  {feature.tag}
                </Text>
              </View>
            </View>

            <Text style={styles.cardDescription}>{feature.description}</Text>

            <View style={styles.divider} />

            {feature.items.map(([item, status]) => (
              <View key={item} style={styles.itemRow}>
                <Text style={styles.itemCheck}>{status}</Text>
                <Text style={styles.itemText}>{item}</Text>
              </View>
            ))}
          </View>
        ))}
      </View>
    </ScrollView>
  );
}
