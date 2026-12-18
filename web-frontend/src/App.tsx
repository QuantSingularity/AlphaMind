import { lazy, Suspense } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  Navigate,
  Route,
  BrowserRouter as Router,
  Routes,
} from "react-router-dom";
import "./App.css";
import { AppLayout } from "./components/AppLayout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { PublicLayout } from "./components/PublicLayout";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { ThemeProvider } from "./contexts/ThemeContext";
import { Spinner } from "./components/ui";

// Pages after sign-in, and the longer public pages, load on demand so the
// landing page and sign-in download less JavaScript.
const About = lazy(() =>
  import("./pages/About").then((m) => ({ default: m.About })),
);
const AlternativeData = lazy(() =>
  import("./pages/AlternativeData").then((m) => ({
    default: m.AlternativeData,
  })),
);
const Backtest = lazy(() =>
  import("./pages/Backtest").then((m) => ({ default: m.Backtest })),
);
const Dashboard = lazy(() =>
  import("./pages/Dashboard").then((m) => ({ default: m.Dashboard })),
);
const Documentation = lazy(() =>
  import("./pages/Documentation").then((m) => ({ default: m.Documentation })),
);
const Portfolio = lazy(() =>
  import("./pages/Portfolio").then((m) => ({ default: m.Portfolio })),
);
const Research = lazy(() =>
  import("./pages/Research").then((m) => ({ default: m.Research })),
);
const RiskManagement = lazy(() =>
  import("./pages/RiskManagement").then((m) => ({ default: m.RiskManagement })),
);
const Settings = lazy(() =>
  import("./pages/Settings").then((m) => ({ default: m.Settings })),
);
const Strategies = lazy(() =>
  import("./pages/Strategies").then((m) => ({ default: m.Strategies })),
);
const Trading = lazy(() =>
  import("./pages/Trading").then((m) => ({ default: m.Trading })),
);
const MarketData = lazy(() =>
  import("./pages/MarketData").then((m) => ({ default: m.MarketData })),
);
import { Home } from "./pages/Home";
import { NotFound } from "./pages/NotFound";
import { SignIn } from "./pages/SignIn";
import { SignUp } from "./pages/SignUp";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      staleTime: 5000,
    },
  },
});

function GuestRoute({ children }: { children: React.ReactElement }) {
  const { isAuthenticated, isInitializing } = useAuth();
  if (isInitializing) return null;
  if (isAuthenticated) return <Navigate to="/dashboard" replace />;
  return children;
}

function AppRoutes() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-[50vh] items-center justify-center">
          <Spinner />
        </div>
      }
    >
      <Routes>
        <Route element={<PublicLayout />}>
          <Route index element={<Home />} />
          <Route path="/documentation" element={<Documentation />} />
          <Route path="/research" element={<Research />} />
          <Route path="/about" element={<About />} />
        </Route>

        <Route
          path="/signin"
          element={
            <GuestRoute>
              <SignIn />
            </GuestRoute>
          }
        />
        <Route
          path="/signup"
          element={
            <GuestRoute>
              <SignUp />
            </GuestRoute>
          }
        />

        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/strategies" element={<Strategies />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/backtest" element={<Backtest />} />
            <Route path="/risk" element={<RiskManagement />} />
            <Route path="/alternative-data" element={<AlternativeData />} />
            <Route path="/market-data" element={<MarketData />} />
            <Route path="/trading" element={<Trading />} />
            <Route path="/settings" element={<Settings />} />
          </Route>
        </Route>

        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider>
          <Router>
            <AppRoutes />
          </Router>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
