import { useEffect, useState } from 'react';
import {
  Box,
  Typography,
  Grid,
  Card,
  CardContent,
  CircularProgress,
  Alert,
  Button,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  MenuItem,
  Chip,
} from '@mui/material';
import DownloadIcon from '@mui/icons-material/Download';
import VisibilityIcon from '@mui/icons-material/Visibility';
import AddIcon from '@mui/icons-material/Add';
import { api, Report } from '../services/api';
import { format } from 'date-fns';

export default function Reports() {
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [customReport, setCustomReport] = useState({
    type: 'custom',
    startDate: '',
    endDate: '',
  });

  useEffect(() => {
    loadReports();
  }, []);

  const loadReports = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getReports();
      setReports(data);
    } catch (err) {
      setError('Failed to load reports.');
      console.error('Error loading reports:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateReport = async () => {
    try {
      setGenerating(true);
      await api.generateReport(customReport);
      setDialogOpen(false);
      setCustomReport({ type: 'custom', startDate: '', endDate: '' });
      await loadReports();
    } catch (err) {
      console.error('Error generating report:', err);
      alert('Failed to generate report');
    } finally {
      setGenerating(false);
    }
  };

  const handleDownload = (report: Report) => {
    // In a real implementation, this would download from S3
    console.log('Downloading report:', report.s3_pdf_key);
    alert(`Download functionality would fetch: ${report.s3_pdf_key}`);
  };

  const handlePreview = (report: Report) => {
    // In a real implementation, this would show a preview
    console.log('Previewing report:', report.report_id);
    alert(`Preview functionality for: ${report.title}`);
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

  return (
    <Box>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Typography variant="h4">
          Reports
        </Typography>
        <Button
          variant="contained"
          startIcon={<AddIcon />}
          onClick={() => setDialogOpen(true)}
        >
          Generate Custom Report
        </Button>
      </Box>

      {/* Report History */}
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            Report History
          </Typography>
          <TableContainer component={Paper}>
            <Table>
              <TableHead>
                <TableRow>
                  <TableCell>Title</TableCell>
                  <TableCell>Type</TableCell>
                  <TableCell>Date Range</TableCell>
                  <TableCell>Generated</TableCell>
                  <TableCell>Actions</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {reports.map((report) => (
                  <TableRow key={report.report_id}>
                    <TableCell>{report.title}</TableCell>
                    <TableCell>
                      <Chip 
                        label={report.report_type} 
                        size="small"
                        color={
                          report.report_type === 'weekly' ? 'primary' :
                          report.report_type === 'monthly' ? 'secondary' :
                          'default'
                        }
                      />
                    </TableCell>
                    <TableCell>
                      {format(new Date(report.date_range.start), 'MMM dd')} - {' '}
                      {format(new Date(report.date_range.end), 'MMM dd, yyyy')}
                    </TableCell>
                    <TableCell>
                      {format(new Date(report.generated_at), 'MMM dd, yyyy HH:mm')}
                    </TableCell>
                    <TableCell>
                      <Box display="flex" gap={1}>
                        <Button
                          size="small"
                          startIcon={<VisibilityIcon />}
                          onClick={() => handlePreview(report)}
                        >
                          Preview
                        </Button>
                        <Button
                          size="small"
                          startIcon={<DownloadIcon />}
                          onClick={() => handleDownload(report)}
                        >
                          Download
                        </Button>
                      </Box>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </CardContent>
      </Card>

      {/* Custom Report Generation Dialog */}
      <Dialog open={dialogOpen} onClose={() => setDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Generate Custom Report</DialogTitle>
        <DialogContent>
          <Grid container spacing={2} sx={{ mt: 1 }}>
            <Grid item xs={12}>
              <TextField
                select
                fullWidth
                label="Report Type"
                value={customReport.type}
                onChange={(e) => setCustomReport({ ...customReport, type: e.target.value })}
              >
                <MenuItem value="custom">Custom</MenuItem>
                <MenuItem value="competitor">Competitor Analysis</MenuItem>
                <MenuItem value="trend">Trend Report</MenuItem>
                <MenuItem value="insight">Insight Summary</MenuItem>
              </TextField>
            </Grid>
            <Grid item xs={12}>
              <TextField
                fullWidth
                type="date"
                label="Start Date"
                value={customReport.startDate}
                onChange={(e) => setCustomReport({ ...customReport, startDate: e.target.value })}
                InputLabelProps={{ shrink: true }}
              />
            </Grid>
            <Grid item xs={12}>
              <TextField
                fullWidth
                type="date"
                label="End Date"
                value={customReport.endDate}
                onChange={(e) => setCustomReport({ ...customReport, endDate: e.target.value })}
                InputLabelProps={{ shrink: true }}
              />
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialogOpen(false)}>Cancel</Button>
          <Button
            onClick={handleGenerateReport}
            variant="contained"
            disabled={generating || !customReport.startDate || !customReport.endDate}
          >
            {generating ? <CircularProgress size={24} /> : 'Generate'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
