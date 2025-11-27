import { useEffect, useState } from 'react';
import {
  Box,
  Typography,
  Grid,
  Card,
  CardContent,
  CircularProgress,
  Alert,
  TextField,
  Chip,
  Paper,
} from '@mui/material';
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import { api, Trend } from '../services/api';

const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#8884D8', '#82CA9D'];

export default function Trends() {
  const [trends, setTrends] = useState<Trend[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    loadTrends();
  }, []);

  const loadTrends = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getTrends();
      setTrends(data);
    } catch (err) {
      setError('Failed to load trends data.');
      console.error('Error loading trends:', err);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <Box display="flex" justifyContent="center" alignItems="center" minHeight="400px">
        <CircularProgress />
      </Box>
    );
  }

  if (error) {
    return <Alert severity="error">{error}</Alert>;
  }

  // Filter trends by search term
  const filteredTrends = trends.filter(t =>
    t.topic.toLowerCase().includes(searchTerm.toLowerCase()) ||
    t.related_keywords.some(k => k.toLowerCase().includes(searchTerm.toLowerCase()))
  );

  // Prepare time series data (mock - group by date)
  const timeSeriesData = filteredTrends
    .sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime())
    .slice(0, 10)
    .map(t => ({
      date: new Date(t.date).toLocaleDateString(),
      mentions: t.mention_count,
      sentiment: t.sentiment_score * 100,
    }));

  // Prepare category breakdown
  const categoryData = Object.entries(
    filteredTrends.reduce((acc, t) => {
      acc[t.category] = (acc[t.category] || 0) + 1;
      return acc;
    }, {} as Record<string, number>)
  ).map(([name, value]) => ({ name, value }));

  // Top growing trends
  const topGrowingTrends = [...filteredTrends]
    .sort((a, b) => b.growth_rate - a.growth_rate)
    .slice(0, 10);

  // Word cloud data (using keywords)
  const allKeywords = filteredTrends.flatMap(t => t.related_keywords);
  const keywordFrequency = allKeywords.reduce((acc, keyword) => {
    acc[keyword] = (acc[keyword] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);

  const wordCloudData = Object.entries(keywordFrequency)
    .sort(([, a], [, b]) => b - a)
    .slice(0, 20);

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Market Trends
      </Typography>

      {/* Search */}
      <Box mb={3}>
        <TextField
          fullWidth
          label="Search trends and keywords"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          placeholder="e.g., sustainable, AI, STEM"
        />
      </Box>

      <Grid container spacing={3}>
        {/* Time Series Graph */}
        <Grid item xs={12} lg={8}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Trend Mentions Over Time
              </Typography>
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={timeSeriesData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="date" />
                  <YAxis yAxisId="left" />
                  <YAxis yAxisId="right" orientation="right" />
                  <Tooltip />
                  <Legend />
                  <Line 
                    yAxisId="left"
                    type="monotone" 
                    dataKey="mentions" 
                    stroke="#1976d2" 
                    name="Mentions"
                  />
                  <Line 
                    yAxisId="right"
                    type="monotone" 
                    dataKey="sentiment" 
                    stroke="#00C49F" 
                    name="Sentiment %"
                  />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Category Breakdown */}
        <Grid item xs={12} lg={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Category Breakdown
              </Typography>
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie
                    data={categoryData}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, percent }) => `${name} ${((percent || 0) * 100).toFixed(0)}%`}
                    outerRadius={80}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {categoryData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Top Growing Trends */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Fastest Growing Trends
              </Typography>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={topGrowingTrends}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="topic" angle={-45} textAnchor="end" height={100} />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="growth_rate" fill="#FF8042" name="Growth Rate" />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Word Cloud (as chips) */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Popular Keywords
              </Typography>
              <Box display="flex" flexWrap="wrap" gap={1}>
                {wordCloudData.map(([keyword, count]) => (
                  <Chip
                    key={keyword}
                    label={`${keyword} (${count})`}
                    size={count > 5 ? 'medium' : 'small'}
                    color={count > 5 ? 'primary' : 'default'}
                  />
                ))}
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Trend List */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                All Trends
              </Typography>
              <Grid container spacing={2}>
                {filteredTrends.map((trend) => (
                  <Grid item xs={12} md={6} key={trend.trend_id}>
                    <Paper sx={{ p: 2 }}>
                      <Typography variant="subtitle1" fontWeight="bold">
                        {trend.topic}
                      </Typography>
                      <Box display="flex" gap={1} my={1}>
                        <Chip label={trend.category} size="small" color="primary" />
                        <Chip 
                          label={`${(trend.sentiment_score * 100).toFixed(0)}% positive`} 
                          size="small" 
                          color="success"
                        />
                        <Chip 
                          label={`${trend.mention_count} mentions`} 
                          size="small" 
                        />
                      </Box>
                      <Typography variant="body2" color="text.secondary">
                        Growth: {(trend.growth_rate * 100).toFixed(1)}% | 
                        Confidence: {(trend.confidence * 100).toFixed(0)}%
                      </Typography>
                      <Box mt={1}>
                        {trend.related_keywords.slice(0, 5).map((keyword, idx) => (
                          <Chip 
                            key={idx} 
                            label={keyword} 
                            size="small" 
                            variant="outlined"
                            sx={{ mr: 0.5, mb: 0.5 }}
                          />
                        ))}
                      </Box>
                    </Paper>
                  </Grid>
                ))}
              </Grid>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
