import { useEffect, useState } from 'react';
import {
  Grid,
  Card,
  CardContent,
  Typography,
  Box,
  CircularProgress,
  Button,
  Alert,
} from '@mui/material';
import BusinessIcon from '@mui/icons-material/Business';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import LightbulbIcon from '@mui/icons-material/Lightbulb';
import UpdateIcon from '@mui/icons-material/Update';
import { api, SystemMetrics } from '../services/api';
import { format } from 'date-fns';

export default function Overview() {
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadMetrics();
  }, []);

  const loadMetrics = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getMetrics();
      setMetrics(data);
    } catch (err) {
      setError('Failed to load metrics. Please check your API connection.');
      console.error('Error loading metrics:', err);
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
    return (
      <Alert severity="error" action={
        <Button color="inherit" size="small" onClick={loadMetrics}>
          Retry
        </Button>
      }>
        {error}
      </Alert>
    );
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Overview Dashboard
      </Typography>
      
      <Grid container spacing={3}>
        {/* Key Metrics */}
        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <BusinessIcon color="primary" sx={{ mr: 1 }} />
                <Typography variant="h6">Competitors</Typography>
              </Box>
              <Typography variant="h3">{metrics?.competitor_count || 0}</Typography>
              <Typography variant="body2" color="text.secondary">
                Monitored companies
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <TrendingUpIcon color="primary" sx={{ mr: 1 }} />
                <Typography variant="h6">Trends</Typography>
              </Box>
              <Typography variant="h3">{metrics?.trend_count || 0}</Typography>
              <Typography variant="body2" color="text.secondary">
                Identified trends
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <LightbulbIcon color="primary" sx={{ mr: 1 }} />
                <Typography variant="h6">Insights</Typography>
              </Box>
              <Typography variant="h3">{metrics?.insight_count || 0}</Typography>
              <Typography variant="body2" color="text.secondary">
                Generated insights
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <UpdateIcon color="primary" sx={{ mr: 1 }} />
                <Typography variant="h6">Last Update</Typography>
              </Box>
              <Typography variant="body1">
                {metrics?.last_update 
                  ? format(new Date(metrics.last_update), 'MMM dd, HH:mm')
                  : 'N/A'}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Latest data refresh
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        {/* Recent Updates Feed */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Recent Updates
              </Typography>
              <Box>
                <Typography variant="body2" color="text.secondary" paragraph>
                  • Competitor monitoring completed at {metrics?.data_freshness?.competitors || 'N/A'}
                </Typography>
                <Typography variant="body2" color="text.secondary" paragraph>
                  • Trend analysis updated at {metrics?.data_freshness?.trends || 'N/A'}
                </Typography>
                <Typography variant="body2" color="text.secondary" paragraph>
                  • New insights generated at {metrics?.data_freshness?.insights || 'N/A'}
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Quick Actions */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Quick Actions
              </Typography>
              <Box display="flex" gap={2} flexWrap="wrap">
                <Button variant="contained" href="/competitors">
                  View Competitors
                </Button>
                <Button variant="contained" href="/trends">
                  Explore Trends
                </Button>
                <Button variant="contained" href="/insights">
                  Review Insights
                </Button>
                <Button variant="outlined" onClick={loadMetrics}>
                  Refresh Data
                </Button>
              </Box>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
