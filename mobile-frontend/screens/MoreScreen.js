import { ScrollView, StyleSheet, View } from "react-native";
import { Button, Divider, Icon, Text, useTheme } from "react-native-paper";
import { TouchableRipple } from "react-native-paper";
import { useDispatch, useSelector } from "react-redux";
import { logoutUser } from "../store/slices/authSlice";
import { confirmAction } from "../utils/confirm";
import { initialsOf } from "../utils/format";

// Everything the web sidebar and header offer that does not fit in the tab bar.
const ITEMS = [
  {
    label: "Home",
    description: "The AlphaMind home page",
    icon: "home-outline",
    route: "Home",
  },
  {
    label: "Trading",
    description: "Place paper orders and view the blotter",
    icon: "swap-horizontal",
    route: "Trading",
  },
  {
    label: "Market Data",
    description: "Delayed quotes and price history",
    icon: "chart-line",
    route: "MarketData",
  },
  {
    label: "Backtesting",
    description: "Run a strategy backtest",
    icon: "chart-timeline-variant",
    route: "Backtest",
  },
  {
    label: "Alternative Data",
    description: "Satellite, filing and sentiment modules",
    icon: "satellite-variant",
    route: "AlternativeData",
  },
  {
    label: "Research",
    description: "Applied research and papers",
    icon: "flask-outline",
    route: "Research",
  },
  {
    label: "Documentation",
    description: "Platform reference and guides",
    icon: "file-document-outline",
    route: "Documentation",
  },
  {
    label: "About",
    description: "Mission, project, and technology",
    icon: "information-outline",
    route: "About",
  },
  {
    label: "Settings",
    description: "Appearance and account",
    icon: "cog-outline",
    route: "Settings",
  },
];

export default function MoreScreen({ navigation }) {
  const theme = useTheme();
  const styles = createStyles(theme);
  const dispatch = useDispatch();
  const user = useSelector((state) => state.auth.user);

  const handleSignOut = () =>
    confirmAction({
      title: "Sign Out",
      message: "Are you sure you want to sign out?",
      confirmLabel: "Sign Out",
      onConfirm: () => dispatch(logoutUser()),
    });

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <View style={styles.hero}>
        <Text style={styles.title}>More</Text>
        <Text style={styles.subtitle}>Research, docs, and workspace</Text>
        {user && (
          <View style={styles.userRow}>
            <View style={styles.avatar}>
              <Text style={styles.avatarText}>
                {initialsOf(user.name || user.email)}
              </Text>
            </View>
            <View style={styles.rowText}>
              <Text style={styles.rowLabel}>
                {user.name || "AlphaMind Trader"}
              </Text>
              {!!user.email && <Text style={styles.rowDesc}>{user.email}</Text>}
            </View>
          </View>
        )}
      </View>

      <View style={styles.section}>
        <View style={styles.card}>
          {ITEMS.map((item, idx) => (
            <View key={item.route}>
              {idx > 0 && <Divider style={styles.divider} />}
              <TouchableRipple
                onPress={() => navigation.navigate(item.route)}
                rippleColor={theme.colors.primaryLight}
              >
                <View style={styles.row}>
                  <View style={styles.iconWrap}>
                    <Icon
                      source={item.icon}
                      size={20}
                      color={theme.colors.primary}
                    />
                  </View>
                  <View style={styles.rowText}>
                    <Text style={styles.rowLabel}>{item.label}</Text>
                    <Text style={styles.rowDesc}>{item.description}</Text>
                  </View>
                  <Icon
                    source="chevron-right"
                    size={22}
                    color={theme.colors.onSurfaceFaint}
                  />
                </View>
              </TouchableRipple>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.signOutSection}>
        <Button
          mode="outlined"
          icon="logout"
          textColor={theme.colors.error}
          style={styles.signOutBtn}
          contentStyle={styles.signOutContent}
          onPress={handleSignOut}
          testID="sign-out-button"
        >
          Sign out
        </Button>
      </View>
    </ScrollView>
  );
}

const createStyles = (theme) =>
  StyleSheet.create({
    avatar: {
      alignItems: "center",
      backgroundColor: theme.colors.primary,
      borderRadius: 20,
      height: 40,
      justifyContent: "center",
      width: 40,
    },
    avatarText: { color: "#ffffff", fontSize: 14, fontWeight: "800" },
    signOutBtn: { borderColor: theme.colors.error, borderRadius: 8 },
    signOutContent: { paddingVertical: 6 },
    signOutSection: { paddingBottom: 32, paddingHorizontal: 16 },
    userRow: {
      alignItems: "center",
      flexDirection: "row",
      gap: 12,
      marginTop: 16,
    },
    card: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      overflow: "hidden",
    },
    container: {
      backgroundColor: theme.colors.background,
      flexGrow: 1,
    },
    divider: {
      backgroundColor: theme.colors.outlineVariant,
    },
    hero: {
      backgroundColor: theme.colors.surface,
      borderBottomColor: theme.colors.outlineVariant,
      borderBottomWidth: 1,
      paddingBottom: 18,
      paddingHorizontal: 16,
      paddingTop: 24,
    },
    iconWrap: {
      alignItems: "center",
      backgroundColor: theme.colors.primaryLight,
      borderRadius: 10,
      height: 38,
      justifyContent: "center",
      width: 38,
    },
    row: {
      alignItems: "center",
      flexDirection: "row",
      gap: 14,
      paddingHorizontal: 16,
      paddingVertical: 16,
    },
    rowDesc: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      marginTop: 2,
    },
    rowLabel: {
      color: theme.colors.onSurface,
      fontSize: 15,
      fontWeight: "700",
    },
    rowText: {
      flex: 1,
    },
    section: {
      padding: 16,
    },
    subtitle: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 14,
    },
    title: {
      color: theme.colors.onBackground,
      fontSize: 28,
      fontWeight: "800",
      letterSpacing: -0.5,
      marginBottom: 4,
    },
  });
