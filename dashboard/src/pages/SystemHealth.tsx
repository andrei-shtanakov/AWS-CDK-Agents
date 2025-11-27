import { useEffect, useState } from 'react';
import {
  Box,
  Typography,
  Grid,
  Card,
  CardContent,
  CircularProgress,
  Alert,
  Chip,
  LinearProgress,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
} from '@mui/material';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import ErrorIcon from '@mui/icons-material/Error';
import WarningIcon from '@mui/icons-material/Warning';
import { api, SystemMetrics } from '../services/api';
import { format, formatDistanceToNow } from 'date-fns';

interface AgentStatus {
  name: string;
  status: 'running' | 'stopped' | 'error';
  lastRun: string;
  successRate: number;
}

export default function SystemHealth() {
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadMetrics();
    // Refresh every 30 seconds
    const interval = setInterval(loadMetrics, 30000);
    return () => clearInterval(interval);
  }, []);

  const loadMetrics = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getMetrics();
      setMetrics(data);
    } catch (err) {
      setError('Failed to load system metrics.');
      console.error('Error loading metrics:', err);
    } finally {
      setLoading(false);
    }
  };

  if (loading && !metrics) {
    return (
      <Box display="flex" justifyContent="center" alignItems="center" minHeight="400px">
        <CircularProgress />
      </Box>
    );
  }

  if (error && !metrics) {
    return <Alert severity="error">{error}</Alert>;
  }

  // Mock agent data - in real implementation, this would come from the API
  const agents: AgentStatus[] = [
    {
      name: 'Competitor Monitor',
      status: metrics?.agent_status?.competitor_monitor === 'running' ? 'running' : 'stopped',
      lastRun: metrics?.data_freshness?.competitors || 'N/A',
      successRate: 98.5,
    },
    {
      name: 'Trend Analyzer',
      status: metrics?.agent_status?.trend_analyzer === 'running' ? 'running' : 'stopped',
      lastRun: metrics?.data_freshness?.trends || 'N/A',
      successRate: 97.2,
    },
    {
      name: 'Insight Generator',
      status: metrics?.agent_status?.insight_generator === 'running' ? 'running' : 'stopped',
      lastRun: metrics?.data_freshness?.insights || 'N/A',
      successRate: 95.8,
    },
    {
      name: 'Report Generator',
      status: metrics?.agent_status?.report_generator === 'running' ? 'running' : 'stopped',
      lastRun: new Date().toISOString(),
      successRate: 99.1,
    },
  ];

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'running':
        return <CheckCircleIcon color="success" />;
      case 'error':
        return <ErrorIcon color="error" />;
      default:
        return <WarningIcon color="warning" />;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'running':
        return 'success';
      case 'error':
        return 'error';
      default:
        return 'warning';
    }
  };

  const calculateUptime = () => {
    // Mock uptime calculation
    return 99.7;
  };

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        System Health Dashboard
      </Typography>

      <Grid container spacing={3}>
        {/* Overall System Status */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Overall System Status
              </Typography>
              <Box display="flex" alignItems="center" gap={2}>
                <CheckCircleIcon color="success" sx={{ fontSize: 40 }} />
                <Box>
                  <Typography variant="h5">All Systems Operational</Typography>
                  <Typography variant="body2" color="text.secondary">
                    Last updated: {format(new Date(), 'MMM dd, yyyy HH:mm:ss')}
                  </Typography>
                </Box>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Agent Status Indicators */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Agent Status
              </Typography>
              <TableContainer component={Paper}>
                <Table>
                  <TableHead>
                    <TableRow>
                      <TableCell>Agent</TableCell>
                      <TableCell>Status</TableCell>
                      <TableCell>Last Run</TableCell>
                      <TableCell>Success Rate</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {agents.map((agent) => (
                      <TableRow key={agent.name}>
                        <TableCell>
                          <Box display="flex" alignItems="center" gap={1}>
                            {getStatusIcon(agent.status)}
                            <Typography>{agent.name}</Typography>
                          </Box>
                        </TableCell>
                        <TableCell>
                          <Chip
                            label={agent.status}
                            color={getStatusColor(agent.status) as any}
                            size="small"
                          />
                        </TableCell>
                        <TableCell>
                          {agent.lastRun !== 'N/A' 
                            ? formatDistanceToNow(new Date(agent.lastRun), { addSuffix: true })
                            : 'N/A'}
                        </TableCell>
                        <TableCell>
                          <Box display="flex" alignItems="center" gap={1}>
                            <LinearProgress
                              variant="determinate"
                              value={agent.successRate}
                              sx={{ width: 100 }}
                              color={agent.successRate > 95 ? 'success' : 'warning'}
                            />
                            <Typography variant="body2">
                              {agent.successRate.toFixed(1)}%
                            </Typography>
                          </Box>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Data Freshness Metrics */}
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Competitor Data
              </Typography>
              <Typography variant="h4" color="primary">
                {metrics?.competitor_count || 0}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Last updated: {metrics?.data_freshness?.competitors 
                  ? formatDistanceToNow(new Date(metrics.data_freshness.competitors), { addSuffix: true })
                  : 'N/A'}
              </Typography>
              <Chip 
                label="Fresh" 
                color="success" 
                size="small" 
                sx={{ mt: 1 }}
              />
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Trend Data
              </Typography>
              <Typography variant="h4" color="primary">
                {metrics?.trend_count || 0}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Last updated: {metrics?.data_freshness?.trends 
                  ? formatDistanceToNow(new Date(metrics.data_freshness.trends), { addSuffix: true })
                  : 'N/A'}
              </Typography>
              <Chip 
                label="Fresh" 
                color="success" 
                size="small" 
                sx={{ mt: 1 }}
              />
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Insight Data
              </Typography>
              <Typography variant="h4" color="primary">
                {metrics?.insight_count || 0}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Last updated: {metrics?.data_freshness?.insights 
                  ? formatDistanceToNow(new Date(metrics.data_freshness.insights), { addSuffix: true })
                  : 'N/A'}
              </Typography>
              <Chip 
                label="Fresh" 
                color="success" 
                size="small" 
                sx={{ mt: 1 }}
              />
            </CardContent>
          </Card>
        </Grid>

        {/* System Uptime */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                System Uptime
              </Typography>
              <Box display="flex" alignItems="center" gap={2}>
                <Box flex={1}>
                  <LinearProgress
                    variant="determinate"
                    value={calculateUptime()}
                    sx={{ height: 10, borderRadius: 5 }}
                    color="success"
                  />
                </Box>
                <Typography variant="h5" color="success.main">
                  {calculateUptime().toFixed(1)}%
                </Typography>
              </Box>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                Last 30 days
              </Typography>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
