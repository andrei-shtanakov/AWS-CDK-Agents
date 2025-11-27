import axios from 'axios';

// API base URL - can be configured via environment variable
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:3000/api';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add request interceptor for authentication
apiClient.interceptors.request.use((config) => {
  const apiKey = localStorage.getItem('apiKey');
  if (apiKey) {
    config.headers['X-API-Key'] = apiKey;
  }
  return config;
});

export interface Competitor {
  competitor_id: string;
  name: string;
  website: string;
  snapshot_timestamp: string;
  products: Product[];
  pricing_changes: PriceChange[];
}

export interface Product {
  product_id: string;
  name: string;
  price: number;
  currency: string;
  age_range: string;
  category: string;
  features: string[];
  url: string;
}

export interface PriceChange {
  product_id: string;
  old_price: number;
  new_price: number;
  change_date: string;
  change_percent: number;
}

export interface Trend {
  trend_id: string;
  topic: string;
  category: string;
  date: string;
  sentiment_score: number;
  mention_count: number;
  growth_rate: number;
  related_keywords: string[];
  confidence: number;
}

export interface Insight {
  insight_id: string;
  type: string;
  title: string;
  description: string;
  target_market: {
    segment: string;
    age_group: string;
  };
  market_size_estimate: {
    value: number;
    currency: string;
  };
  confidence_score: number;
  supporting_data: {
    trends: string[];
    competitor_gaps: string[];
  };
  recommendations: Recommendation[];
  generated_at: string;
}

export interface Recommendation {
  action: string;
  priority: string;
  timeline: string;
}

export interface Report {
  report_id: string;
  report_type: string;
  title: string;
  date_range: {
    start: string;
    end: string;
  };
  generated_at: string;
  s3_pdf_key: string;
}

export interface SystemMetrics {
  competitor_count: number;
  trend_count: number;
  insight_count: number;
  last_update: string;
  agent_status: {
    competitor_monitor: string;
    trend_analyzer: string;
    insight_generator: string;
    report_generator: string;
  };
  data_freshness: {
    competitors: string;
    trends: string;
    insights: string;
  };
}

// API methods
export const api = {
  // Competitors
  getCompetitors: async () => {
    const response = await apiClient.get<Competitor[]>('/competitors');
    return response.data;
  },

  getCompetitor: async (id: string) => {
    const response = await apiClient.get<Competitor>(`/competitors/${id}`);
    return response.data;
  },

  // Trends
  getTrends: async (params?: { category?: string; startDate?: string; endDate?: string }) => {
    const response = await apiClient.get<Trend[]>('/trends', { params });
    return response.data;
  },

  getTrend: async (id: string) => {
    const response = await apiClient.get<Trend>(`/trends/${id}`);
    return response.data;
  },

  // Insights
  getInsights: async (params?: { type?: string; minConfidence?: number }) => {
    const response = await apiClient.get<Insight[]>('/insights', { params });
    return response.data;
  },

  getInsight: async (id: string) => {
    const response = await apiClient.get<Insight>(`/insights/${id}`);
    return response.data;
  },

  // Reports
  getReports: async () => {
    const response = await apiClient.get<Report[]>('/reports');
    return response.data;
  },

  generateReport: async (params: { type: string; startDate: string; endDate: string }) => {
    const response = await apiClient.post<Report>('/reports/generate', params);
    return response.data;
  },

  // Metrics
  getMetrics: async () => {
    const response = await apiClient.get<SystemMetrics>('/metrics');
    return response.data;
  },

  // Export
  exportData: async (format: 'csv' | 'json' | 'parquet', dataType: string) => {
    const response = await apiClient.get(`/export/${dataType}`, {
      params: { format },
      responseType: 'blob',
    });
    return response.data;
  },
};
