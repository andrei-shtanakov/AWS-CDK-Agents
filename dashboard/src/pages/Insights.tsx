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
  MenuItem,
  Chip,
  Button,
  Slider,
  Paper,
  Divider,
} from '@mui/material';
import DownloadIcon from '@mui/icons-material/Download';
import { api, Insight } from '../services/api';
import { format } from 'date-fns';

export default function Insights() {
  const [insights, setInsights] = useState<Insight[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [typeFilter, setTypeFilter] = useState<string>('all');
  const [minConfidence, setMinConfidence] = useState<number>(0);

  useEffect(() => {
    loadInsights();
  }, []);

  const loadInsights = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getInsights();
      setInsights(data);
    } catch (err) {
      setError('Failed to load insights data.');
      console.error('Error loading insights:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async (format: 'csv' | 'json') => {
    try {
      const blob = await api.exportData(format, 'insights');
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `insights.${format}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      console.error('Export failed:', err);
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

  // Get unique types
  const types = Array.from(new Set(insights.map(i => i.type)));

  // Filter insights
  const filteredInsights = insights.filter(i => 
    (typeFilter === 'all' || i.type === typeFilter) &&
    i.confidence_score >= minConfidence
  );

  // Sort by confidence score
  const sortedInsights = [...filteredInsights].sort((a, b) => 
    b.confidence_score - a.confidence_score
  );

  return (
    <Box>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Typography variant="h4">
          AI-Generated Insights
        </Typography>
        <Box display="flex" gap={1}>
          <Button 
            variant="outlined" 
            startIcon={<DownloadIcon />}
            onClick={() => handleExport('csv')}
          >
            Export CSV
          </Button>
          <Button 
            variant="outlined" 
            startIcon={<DownloadIcon />}
            onClick={() => handleExport('json')}
          >
            Export JSON
          </Button>
        </Box>
      </Box>

      {/* Filters */}
      <Grid container spacing={2} mb={3}>
        <Grid item xs={12} md={4}>
          <TextField
            select
            fullWidth
            label="Type"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
          >
            <MenuItem value="all">All Types</MenuItem>
            {types.map(type => (
              <MenuItem key={type} value={type}>{type}</MenuItem>
            ))}
          </TextField>
        </Grid>
        <Grid item xs={12} md={8}>
          <Typography gutterBottom>
            Minimum Confidence: {minConfidence}%
          </Typography>
          <Slider
            value={minConfidence}
            onChange={(_, value) => setMinConfidence(value as number)}
            min={0}
            max={100}
            valueLabelDisplay="auto"
          />
        </Grid>
      </Grid>

      {/* Insights Cards */}
      <Grid container spacing={3}>
        {sortedInsights.map((insight) => (
          <Grid item xs={12} key={insight.insight_id}>
            <Card>
              <CardContent>
                <Box display="flex" justifyContent="space-between" alignItems="start" mb={2}>
                  <Box>
                    <Typography variant="h5" gutterBottom>
                      {insight.title}
                    </Typography>
                    <Box display="flex" gap={1} mb={2}>
                      <Chip label={insight.type} color="primary" size="small" />
                      <Chip 
                        label={`${insight.confidence_score}% confidence`}
                        color={insight.confidence_score >= 80 ? 'success' : 'warning'}
                        size="small"
                      />
                      <Chip 
                        label={insight.target_market.age_group}
                        size="small"
                        variant="outlined"
                      />
                    </Box>
                  </Box>
                  <Paper sx={{ p: 2, textAlign: 'center', minWidth: 100 }}>
                    <Typography variant="h4" color="primary">
                      {insight.confidence_score}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      Score
                    </Typography>
                  </Paper>
                </Box>

                <Typography variant="body1" paragraph>
                  {insight.description}
                </Typography>

                <Divider sx={{ my: 2 }} />

                <Grid container spacing={2}>
                  <Grid item xs={12} md={6}>
                    <Typography variant="subtitle2" gutterBottom>
                      Target Market
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {insight.target_market.segment}
                    </Typography>
                  </Grid>
                  <Grid item xs={12} md={6}>
                    <Typography variant="subtitle2" gutterBottom>
                      Market Size Estimate
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {insight.market_size_estimate.currency} {
                        (insight.market_size_estimate.value / 1000000).toFixed(1)
                      }M annually
                    </Typography>
                  </Grid>
                </Grid>

                <Divider sx={{ my: 2 }} />

                <Typography variant="subtitle2" gutterBottom>
                  Recommendations
                </Typography>
                <Box component="ul" sx={{ pl: 2 }}>
                  {insight.recommendations.map((rec, idx) => (
                    <li key={idx}>
                      <Typography variant="body2">
                        <strong>{rec.action}</strong> - {rec.priority} priority, {rec.timeline}
                      </Typography>
                    </li>
                  ))}
                </Box>

                <Divider sx={{ my: 2 }} />

                <Typography variant="subtitle2" gutterBottom>
                  Supporting Evidence
                </Typography>
                <Box display="flex" gap={1} flexWrap="wrap">
                  {insight.supporting_data.trends.map((trendId) => (
                    <Chip 
                      key={trendId} 
                      label={`Trend: ${trendId}`} 
                      size="small" 
                      variant="outlined"
                    />
                  ))}
                  {insight.supporting_data.competitor_gaps.map((gap) => (
                    <Chip 
                      key={gap} 
                      label={`Gap: ${gap}`} 
                      size="small" 
                      variant="outlined"
                      color="secondary"
                    />
                  ))}
                </Box>

                <Box mt={2}>
                  <Typography variant="caption" color="text.secondary">
                    Generated: {format(new Date(insight.generated_at), 'MMM dd, yyyy HH:mm')}
                  </Typography>
                </Box>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>

      {sortedInsights.length === 0 && (
        <Alert severity="info">
          No insights match your current filters. Try adjusting the confidence threshold or type filter.
        </Alert>
      )}
    </Box>
  );
}
