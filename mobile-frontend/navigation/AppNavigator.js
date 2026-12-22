import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { Pressable } from "react-native";
import { Icon, useTheme } from "react-native-paper";
import { useSelector } from "react-redux";
import { LogoMark, Wordmark } from "../components/Brand";
import HeaderActions from "../components/HeaderActions";
import AboutScreen from "../screens/AboutScreen";
import AlternativeDataScreen from "../screens/AlternativeDataScreen";
import BacktestScreen from "../screens/BacktestScreen";
import DashboardScreen from "../screens/DashboardScreen";
import DocumentationScreen from "../screens/DocumentationScreen";
import HomeScreen from "../screens/HomeScreen";
import LoginScreen from "../screens/LoginScreen";
import MarketDataScreen from "../screens/MarketDataScreen";
import MoreScreen from "../screens/MoreScreen";
import PortfolioScreen from "../screens/PortfolioScreen";
import RegisterScreen from "../screens/RegisterScreen";
import ResearchScreen from "../screens/ResearchScreen";
import RiskScreen from "../screens/RiskScreen";
import SettingsScreen from "../screens/SettingsScreen";
import StrategiesScreen from "../screens/StrategiesScreen";
import TradingScreen from "../screens/TradingScreen";

// One root stack for the whole app, like the web router:
//   public   Home (the first screen), Documentation, Research, About
//   guests   Login, Register
//   signed in   Tabs (Dashboard, Strategies, Portfolio, Risk, More) plus
//               Trading, Market Data, Backtesting, Alternative Data, Settings
// The app always opens on Home; signing in or out resets to Tabs / Home
// (see AuthRedirect in App.js).

// Screens that draw their own top bar (Home, the tabs, sign in / up). The
// stack's default headerRight is cleared too, so a hidden native header does
// not mount a second copy of the account menu.
const noHeader = { headerShown: false, headerRight: () => null };

const Tab = createBottomTabNavigator();
const Stack = createNativeStackNavigator();

function TabBarIcon({ name, color, size }) {
  return <Icon source={name} color={color} size={size} />;
}

function MainTabs() {
  const theme = useTheme();

  return (
    <Tab.Navigator
      initialRouteName="Dashboard"
      screenOptions={({ navigation }) => ({
        headerShown: true,
        headerStyle: { backgroundColor: theme.colors.surface },
        headerShadowVisible: false,
        headerTitle: () => <Wordmark size={19} />,
        headerTitleAlign: "left",
        headerLeft: () => (
          <Pressable
            onPress={() => navigation.getParent()?.navigate("Home")}
            accessibilityRole="button"
            accessibilityLabel="Go to the AlphaMind home page"
            style={{ marginLeft: 16 }}
          >
            <LogoMark size={28} />
          </Pressable>
        ),
        headerRight: () => <HeaderActions />,
        tabBarActiveTintColor: theme.colors.primary,
        tabBarInactiveTintColor: theme.colors.onSurfaceVariant,
        tabBarStyle: {
          backgroundColor: theme.colors.surface,
          borderTopColor: theme.colors.outlineVariant,
        },
      })}
    >
      <Tab.Screen
        name="Dashboard"
        component={DashboardScreen}
        options={{
          tabBarIcon: (props) => (
            <TabBarIcon name="view-dashboard-outline" {...props} />
          ),
        }}
      />
      <Tab.Screen
        name="Strategies"
        component={StrategiesScreen}
        options={{
          tabBarIcon: (props) => <TabBarIcon name="trending-up" {...props} />,
        }}
      />
      <Tab.Screen
        name="Portfolio"
        component={PortfolioScreen}
        options={{
          tabBarIcon: (props) => (
            <TabBarIcon name="briefcase-outline" {...props} />
          ),
        }}
      />
      <Tab.Screen
        name="Risk"
        component={RiskScreen}
        options={{
          tabBarIcon: (props) => (
            <TabBarIcon name="shield-alert-outline" {...props} />
          ),
        }}
      />
      <Tab.Screen
        name="More"
        component={MoreScreen}
        options={{
          tabBarIcon: (props) => (
            <TabBarIcon name="dots-horizontal" {...props} />
          ),
        }}
      />
    </Tab.Navigator>
  );
}

export default function AppNavigator() {
  const theme = useTheme();
  const isAuthenticated = useSelector((state) => state.auth.isAuthenticated);

  return (
    <Stack.Navigator
      initialRouteName="Home"
      screenOptions={{
        headerStyle: { backgroundColor: theme.colors.surface },
        headerTintColor: theme.colors.onSurface,
        headerTitleStyle: { fontWeight: "700" },
        contentStyle: { backgroundColor: theme.colors.background },
        headerRight: () => <HeaderActions />,
      }}
    >
      {/* Public: available before and after sign in */}
      <Stack.Screen name="Home" component={HomeScreen} options={noHeader} />
      <Stack.Screen name="Documentation" component={DocumentationScreen} />
      <Stack.Screen
        name="Research"
        component={ResearchScreen}
        options={{ title: "Research" }}
      />
      <Stack.Screen name="About" component={AboutScreen} />

      {isAuthenticated ? (
        <>
          <Stack.Screen name="Tabs" component={MainTabs} options={noHeader} />
          <Stack.Screen name="Trading" component={TradingScreen} />
          <Stack.Screen
            name="MarketData"
            component={MarketDataScreen}
            options={{ title: "Market Data" }}
          />
          <Stack.Screen
            name="Backtest"
            component={BacktestScreen}
            options={{ title: "Backtesting" }}
          />
          <Stack.Screen
            name="AlternativeData"
            component={AlternativeDataScreen}
            options={{ title: "Alternative Data" }}
          />
          <Stack.Screen name="Settings" component={SettingsScreen} />
        </>
      ) : (
        <>
          <Stack.Screen
            name="Login"
            component={LoginScreen}
            options={noHeader}
          />
          <Stack.Screen
            name="Register"
            component={RegisterScreen}
            options={noHeader}
          />
        </>
      )}
    </Stack.Navigator>
  );
}
