import { API_ENDPOINTS } from "../constants/config";
import api from "./api";

export const researchService = {
  // ── Research papers (legacy endpoints kept for backward compat) ──────────

  /**
   * Get research papers with optional filters.
   * Uses the legacy /api/research/papers path that the existing test suite covers.
   */
  getPapers: async (filters = {}) => {
    const response = await api.get(API_ENDPOINTS.RESEARCH.PAPERS, {
      params: filters,
    });
    return response.data;
  },

  /**
   * Get a single research paper by ID.
   */
  getPaperDetails: async (id) => {
    const response = await api.get(API_ENDPOINTS.RESEARCH.DETAILS(id));
    return response.data;
  },

  // ── Alternative data (v1 endpoints) ─────────────────────────────────────

  getAlternativeDataSources: async () => {
    const response = await api.get(API_ENDPOINTS.ALTERNATIVE_DATA.SOURCES);
    return response.data;
  },

  getAlternativeData: async (sourceId, params = {}) => {
    const response = await api.get(
      API_ENDPOINTS.ALTERNATIVE_DATA.DATA(sourceId),
      { params },
    );
    return response.data;
  },

  // ── Risk ─────────────────────────────────────────────────────────────────

  getRiskMetrics: async () => {
    const response = await api.get(API_ENDPOINTS.RISK.METRICS);
    return response.data;
  },

  getStressScenarios: async () => {
    const response = await api.get(API_ENDPOINTS.RISK.STRESS);
    return response.data;
  },

  getCorrelationMatrix: async () => {
    const response = await api.get(API_ENDPOINTS.RISK.CORRELATION);
    return response.data;
  },

  // Risk profile scores (0-100) per dimension; unmeasured ones are null.
  getRiskRadar: async () => {
    const response = await api.get(API_ENDPOINTS.RISK.RADAR);
    return response.data;
  },

  // ── Strategies ───────────────────────────────────────────────────────────

  getStrategies: async () => {
    const response = await api.get(API_ENDPOINTS.STRATEGIES.LIST);
    return response.data;
  },

  // ── Backtest ─────────────────────────────────────────────────────────────

  // A DDPG run trains a model, so it can take minutes: allow ten.
  runBacktest: async (strategyId, startDate, endDate, initialCapital) => {
    const response = await api.post(
      API_ENDPOINTS.BACKTEST.RUN,
      { strategyId, startDate, endDate, initialCapital },
      { timeout: 600000 },
    );
    return response.data;
  },

  // Fresh comparison of the SPY rules and buy-and-hold on one price
  // snapshot. Leaves saved runs unchanged.
  // body: { startDate, endDate, initialCapital, commissionBps, slippageBps }
  compareSpy: async (body) => {
    const response = await api.post(API_ENDPOINTS.BACKTEST.COMPARE, body, {
      timeout: 120000,
    });
    return response.data;
  },
};
