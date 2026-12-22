# AlphaMind Mobile Frontend

## Overview

The mobile-frontend directory contains the React Native mobile application for AlphaMind, providing traders with on-the-go access to portfolio monitoring, alerts, and trading capabilities. This cross-platform mobile application delivers a responsive and intuitive interface for monitoring investments and executing trades from any mobile device.

## Features

The mobile application provides the following key features:

- **Authentication**: Complete login and registration system with JWT token management
- **Portfolio Monitoring**: Real-time tracking of portfolio performance with KPI cards
- **Strategies**: save a private strategy (momentum, mean reversion, moving
  average trend or DDPG), activate it, edit its parameters, and read its stored
  backtest runs
- **Backtesting**: run a strategy on historical prices, see what the run
  measured (dates, capital, price source, seed), and compare the SPY rules and
  buy-and-hold on one price snapshot
- **Dashboard**: Visual analytics and performance metrics with refresh capability
- **Research Access**: Browse and access research papers and publications
- **Settings Management**: Theme preferences, notification settings, and user profile
- **State Management**: Redux Toolkit for centralized state management
- **Offline Support**: Mock data mode for development without backend
- **API Integration**: Axios-based API client with interceptors for authentication

## Design System and Navigation

The mobile app shares the web frontend's "Quant Terminal" design language: an
indigo brand with a cyan accent, color-coded positive and negative deltas, and a
first-class light and dark mode driven by the in-app theme preference (System,
Light, or Dark) from Settings.

Navigation flow:

1. The app always starts on the public **Home** page (hero, capabilities,
   backtests on real prices, AI / ML core), signed in or not. It mirrors the
   web Home page. Guests get "Get started free" and "Sign in"; signed-in users
   get "Open dashboard".
2. Documentation, Research and About are public, like the web app, so they can
   be opened from Home before signing in.
3. Signing in or creating an account lands on the dashboard; signing out
   returns to Home.
4. Signed-in users see a bottom tab bar: Dashboard, Strategies, Portfolio,
   Risk, and More. The More tab links to Home, Trading, Market Data,
   Backtesting, Alternative Data, Research, Documentation, About, and
   Settings, and has a Sign out button.
5. If the API rejects the stored token (expired session), the app signs out and
   returns to Home, like the web app.
6. Every signed-in header carries an account menu (avatar) with Account
   settings, Home and **Sign out**, like the web header's user menu.

## Technology Stack

- **Framework**: React Native (Expo)
- **State Management**: Redux Toolkit
- **Navigation**: React Navigation (Bottom Tabs, Native Stack)
- **UI Components**: React Native Paper (Material Design 3)
- **Charts**: Victory Native, React Native Chart Kit
- **API Client**: Axios
- **Testing**: Jest, React Native Testing Library
- **Code Quality**: ESLint, Prettier

## Directory Structure

```
mobile-frontend/
├── __tests__/                 # Test files
│   ├── components/           # Component tests
│   ├── screens/              # Screen tests
│   ├── services/             # Service tests
│   ├── store/                # Redux tests
│   └── integration/          # Integration tests
├── assets/                    # Static assets (images, fonts)
├── components/                # Reusable UI components
│   ├── Brand.js               # Logo mark and wordmark
│   ├── DataSourceBadge.js     # Which market data provider is active
│   ├── EquityChart.js         # SVG equity / drawdown chart
│   ├── ErrorMessage.js
│   ├── HeaderActions.js       # Theme toggle + account menu / Sign in
│   ├── KPICard.js
│   ├── LoadingSpinner.js
│   ├── CompareSpy.js          # Compare the SPY rules and buy-and-hold
│   ├── RunHistory.js          # A strategy's stored backtest runs, CSV share
│   ├── RunLabel.js            # Dates, capital, symbol, price source, seed
│   ├── StrategyBuilder.js     # Save a private strategy
│   ├── ThemeToggle.js
│   └── UserMenu.js            # Account menu with Sign out
├── constants/                 # Application constants
│   ├── config.js             # API and app configuration
│   └── theme.js              # Theme definitions
├── hooks/                     # Custom React hooks
├── navigation/                # Navigation configuration
│   ├── AppNavigator.js       # Root stack: Home first, public, guest and signed-in screens
│   └── navigationRef.js      # Lets App.js reset to Home / Dashboard on sign out / in
├── screens/                   # Screen components
│   ├── AboutScreen.js
│   ├── AlternativeDataScreen.js
│   ├── BacktestScreen.js
│   ├── DashboardScreen.js     # Trading dashboard (signed-in landing tab)
│   ├── DocumentationScreen.js
│   ├── HomeScreen.js          # Public home page (first screen of the app)
│   ├── LoginScreen.js
│   ├── MarketDataScreen.js
│   ├── MoreScreen.js
│   ├── PortfolioScreen.js
│   ├── RegisterScreen.js
│   ├── ResearchScreen.js
│   ├── RiskScreen.js
│   ├── SettingsScreen.js
│   ├── StrategiesScreen.js
│   └── TradingScreen.js
├── services/             # Service tests
│   ├── store/                # Redux tests
│   └── integration/          # Integration tests
├── assets/                    # Static assets (images, fonts)
├── components/                # Reusable UI components
│   ├── Brand.js               # Logo mark and wordmark
│   ├── DataSourceBadge.js     # Which market data provider is active
│   ├── EquityChart.js         # SVG equity / drawdown chart
│   ├── ErrorMessage.js
│   ├── HeaderActions.js       # Theme toggle + account menu / Sign in
│   ├── KPICard.js
│   ├── LoadingSpinner.js
│   ├── ThemeToggle.js
│   └── UserMenu.js            # Account menu with Sign out
├── constants/                 # Application constants
│   ├── config.js             # API and app configuration
│   └── theme.js              # Theme definitions
├── hooks/                     # Custom React hooks
├── navigation/                # Navigation configuration
│   ├── AppNavigator.js       # Root stack: Home first, public, guest and signed-in screens
│   └── navigationRef.js      # Lets App.js reset to Home / Dashboard on sign out / in
├── screens/                   # Screen components
│   ├── DocumentationScreen.js
│   ├── FeaturesScreen.js
│   ├── HomeScreen.js
│   ├── LoginScreen.js
│   ├── RegisterScreen.js
│   ├── ResearchScreen.js
│   └── SettingsScreen.js
├── services/                  # API and external services
│   ├── api.js                # Axios instance with interceptors
│   ├── authService.js        # Authentication API
│   ├── marketService.js      # Market data API
│   ├── sessionEvents.js      # 401 from the API -> sign out
│   ├── portfolioService.js   # Portfolio API
│   ├── researchService.js    # Research, risk and alternative data API
│   └── strategyService.js    # Strategies API
├── store/                     # Redux store
│   ├── index.js              # Store configuration
│   └── slices/               # Redux slices
│       ├── authSlice.js
│       ├── portfolioSlice.js
│       ├── settingsSlice.js
│       └── strategiesSlice.js
├── utils/                     # confirm.js (Sign out / Close dialogs), csv.js, format.js, strategyBuilder.js
├── App.js                     # Root component
├── index.js                   # App entry point
├── app.json                   # Expo configuration
├── babel.config.js            # Babel configuration
├── jest.config.js             # Jest configuration
├── jest.setup.js              # Jest setup file
├── package.json               # Dependencies and scripts
├── .env.example               # Environment variables template
└── .env                       # Environment variables (create from .env.example)
```

## Getting Started

### Prerequisites

- Node.js 16+
- npm or yarn
- Expo CLI
- iOS Simulator (macOS) or Android Emulator/Device

### Installation

1. Navigate to the mobile-frontend directory:

   ```bash
   cd mobile-frontend
   ```

2. Install dependencies:

   ```bash
   npm install
   ```

3. Create environment file:

   ```bash
   cp .env.example .env
   ```

   Edit `.env` to configure your settings:
   - Set `API_BASE_URL` to your backend URL (default: http://localhost:5000)
   - Set `ENABLE_MOCK_DATA=true` for offline development

### Running the Application

#### Development Mode

Start the Expo development server:

```bash
npm start
```

This will open the Expo DevTools in your browser. From there, you can:

- Press `i` to open iOS Simulator
- Press `a` to open Android Emulator
- Scan QR code with Expo Go app on your phone

#### Run on Specific Platform

```bash
# iOS
npm run ios

# Android
npm run android

# Web
npm run web
```

### Backend Integration

The mobile app integrates with the AlphaMind backend API.

#### Running with Backend

1. **Start the backend server** (from repository root):

   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   python src/main.py
   ```

   The backend should start on `http://localhost:5000`

2. **Configure mobile app** to connect to backend:
   - Edit `.env` and set `ENABLE_MOCK_DATA=false`
   - Set `API_BASE_URL=http://localhost:5000` (or your backend URL)
   - For physical devices, use your computer's IP address instead of localhost

3. **Start mobile app**:
   ```bash
   npm start
   ```

#### Running without Backend (Mock Data)

For development without backend:

- Set `ENABLE_MOCK_DATA=true` in `.env`
- The app will use mock data from services (portfolioService, researchService)

## Testing

### Run Tests

```bash
# Run all tests
npm test

# Run tests with coverage
npm run test:coverage

# Run tests in watch mode
npm run test:watch

# Run specific test
npm test -- --testPathPattern="authService"
```

### Test Coverage

Current test suites:

- ✅ Authentication service tests
- ✅ Redux store slice tests
- ✅ Configuration tests
- ✅ API integration tests

## Code Quality

### Linting

```bash
# Check for linting errors
npm run lint

# Auto-fix linting errors
npm run lint:fix
```

### Formatting

```bash
# Check code formatting
npm run format:check

# Auto-format code
npm run format
```

## Configuration

### Environment Variables

Create a `.env` file based on `.env.example`:

```env
# API Configuration
API_BASE_URL=http://localhost:5000
API_TIMEOUT=30000

# Feature Flags
ENABLE_MOCK_DATA=false        # Use mock data instead of API
ENABLE_OFFLINE_MODE=true      # Enable offline capabilities

# Environment
NODE_ENV=development
```

### Theme Customization

Themes are defined in `constants/theme.js`. You can customize:

- Light theme colors
- Dark theme colors
- Component-specific styling

Users can switch themes in Settings screen.

## Key Features Implementation

### Authentication

- JWT token-based authentication
- Login and registration screens
- Auto-login with stored credentials
- Token refresh handling
- Secure token storage with AsyncStorage

### State Management

- Redux Toolkit for centralized state
- Async thunks for API calls
- Slices for auth, portfolio, strategies, and settings
- Persistent state with AsyncStorage

### API Integration

- Axios client with interceptors
- Automatic token injection
- Error handling and retry logic
- Mock data support for offline development

### Navigation

- One root stack that starts on the public Home page
- Public screens (Home, Documentation, Research, About), guest screens (Sign
  in, Create account) and signed-in screens (tabs, Trading, Market Data,
  Backtesting, Alternative Data, Settings); protected screens are only
  registered while signed in
- Bottom tabs for the main workspace: Dashboard, Strategies, Portfolio, Risk,
  More
- Signing in resets to the dashboard; signing out resets to Home

## Building for Production

### Android

```bash
# Generate APK
expo build:android

# Or using EAS Build (recommended)
eas build --platform android
```

### iOS

```bash
# Generate IPA
expo build:ios

# Or using EAS Build (recommended)
eas build --platform ios
```

## Troubleshooting

### Common Issues

1. **Metro bundler cache issues**:

   ```bash
   expo start -c
   ```

2. **Node modules issues**:

   ```bash
   rm -rf node_modules
   npm install
   ```

3. **iOS Simulator not opening**:

   ```bash
   # Ensure Xcode is installed
   xcode-select --install
   ```

4. **Android Emulator issues**:
   - Ensure Android Studio is installed
   - Create an AVD (Android Virtual Device)
   - Start emulator before running `npm run android`

5. **Backend connection issues**:
   - Check backend is running on correct port
   - For physical devices, use computer's IP instead of localhost
   - Check firewall settings

## Performance Optimization

- Redux state normalized and optimized
- Memoized selectors and components
- Lazy loading for heavy screens
- Image optimization with caching
- Pull-to-refresh for data updates

## Accessibility

- Semantic labeling for screen readers
- Sufficient color contrast
- Touch target sizes (minimum 44x44)
- Keyboard navigation support

## Security

- Secure token storage with AsyncStorage
- No sensitive data in Redux state
- HTTPS enforcement for API calls
- Token expiration handling
- Input validation and sanitization
