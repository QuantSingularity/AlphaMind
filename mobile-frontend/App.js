import {
  DarkTheme as NavDarkTheme,
  DefaultTheme as NavDefaultTheme,
  NavigationContainer,
} from "@react-navigation/native";
import { StatusBar } from "expo-status-bar";
import { useEffect, useRef, useState } from "react";
import { useColorScheme } from "react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { SafeAreaProvider } from "react-native-safe-area-context";
import {
  Provider as ReduxProvider,
  useDispatch,
  useSelector,
} from "react-redux";
import LoadingSpinner from "./components/LoadingSpinner";
import { darkTheme, lightTheme } from "./constants/theme";
import AppNavigator from "./navigation/AppNavigator";
import { navigationRef } from "./navigation/navigationRef";
import store from "./store";
import { onSessionExpired } from "./services/sessionEvents";
import { checkAuth, sessionExpired } from "./store/slices/authSlice";
import { loadSavedSettings } from "./store/slices/settingsSlice";

function AppContent() {
  const dispatch = useDispatch();
  const isAuthenticated = useSelector((state) => state.auth.isAuthenticated);
  const { theme: themePreference } = useSelector((state) => state.settings);
  const systemColorScheme = useColorScheme();

  // `ready` flips once the saved session and settings have been read. It is
  // separate from auth.loading on purpose: signing in or out also sets
  // auth.loading, and swapping the whole navigator for a spinner at that point
  // would throw away the screen the user is on.
  const [ready, setReady] = useState(false);
  const previousAuth = useRef(null);

  useEffect(() => {
    dispatch(loadSavedSettings());
    dispatch(checkAuth()).finally(() => setReady(true));
  }, [dispatch]);

  // The API rejected the stored token: sign out (the effect below then
  // returns to Home), like the web app.
  useEffect(
    () => onSessionExpired(() => dispatch(sessionExpired())),
    [dispatch],
  );

  // The app always starts on Home. After that, signing in lands on the
  // dashboard and signing out returns to Home.
  useEffect(() => {
    if (!ready) return;
    if (previousAuth.current === null) {
      previousAuth.current = isAuthenticated;
      return;
    }
    if (previousAuth.current === isAuthenticated) return;
    previousAuth.current = isAuthenticated;
    if (navigationRef.isReady()) {
      navigationRef.resetRoot({
        index: 0,
        routes: [{ name: isAuthenticated ? "Tabs" : "Home" }],
      });
    }
  }, [isAuthenticated, ready]);

  const effectiveTheme =
    themePreference === "system"
      ? systemColorScheme === "dark"
        ? "dark"
        : "light"
      : themePreference;

  const theme = effectiveTheme === "dark" ? darkTheme : lightTheme;

  const navTheme = effectiveTheme === "dark" ? NavDarkTheme : NavDefaultTheme;
  const navigationTheme = {
    ...navTheme,
    colors: {
      ...navTheme.colors,
      primary: theme.colors.primary,
      background: theme.colors.background,
      card: theme.colors.surface,
      text: theme.colors.onSurface,
      border: theme.colors.outlineVariant,
      notification: theme.colors.primary,
    },
  };

  if (!ready) {
    return (
      <PaperProvider theme={theme}>
        <LoadingSpinner message="Loading AlphaMind..." />
      </PaperProvider>
    );
  }

  return (
    <PaperProvider theme={theme}>
      <StatusBar style={effectiveTheme === "dark" ? "light" : "dark"} />
      <NavigationContainer theme={navigationTheme} ref={navigationRef}>
        <AppNavigator />
      </NavigationContainer>
    </PaperProvider>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <ReduxProvider store={store}>
        <AppContent />
      </ReduxProvider>
    </SafeAreaProvider>
  );
}
