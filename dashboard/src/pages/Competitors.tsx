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
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Chip,
} from '@mui/material';
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import { api, Competitor } from '../services/api';

export default function Competitors() {
  const [competitors, setCompetitors] = useState<Competitor[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string>('all');

  useEffect(() => {
    loadCompetitors();
  }, []);

  const loadCompetitors = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getCompetitors();
      setCompetitors(data);
    } catch (err) {
      setError('Failed to load competitors data.');
      console.error('Error loading competitors:', err);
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

  // Extract all products from all competitors
  const allProducts = competitors.flatMap(c => 
    c.products.map(p => ({ ...p, competitor: c.name }))
  );

  // Filter by category
  const filteredProducts = selectedCategory === 'all' 
    ? allProducts 
    : allProducts.filter(p => p.category === selectedCategory);

  // Get unique categories
  const categories = Array.from(new Set(allProducts.map(p => p.category)));

  // Prepare pricing comparison data
  const pricingData = competitors.map(c => ({
    name: c.name,
    avgPrice: c.products.length > 0 
      ? c.products.reduce((sum, p) => sum + p.price, 0) / c.products.length 
      : 0,
    productCount: c.products.length,
  }));

  // Prepare price change data
  const priceChangeData = competitors.flatMap(c =>
    c.pricing_changes.slice(0, 5).map(pc => ({
      competitor: c.name,
      product: pc.product_id,
      change: pc.change_percent,
    }))
  );

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Competitor Analysis
      </Typography>

      {/* Filters */}
      <Box mb={3}>
        <TextField
          select
          label="Category"
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          sx={{ minWidth: 200 }}
        >
          <MenuItem value="all">All Categories</MenuItem>
          {categories.map(cat => (
            <MenuItem key={cat} value={cat}>{cat}</MenuItem>
          ))}
        </TextField>
      </Box>

      <Grid container spacing={3}>
        {/* Pricing Comparison Chart */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Average Pricing Comparison
              </Typography>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={pricingData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="avgPrice" fill="#1976d2" name="Avg Price (€)" />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Product Count Comparison */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Product Portfolio Size
              </Typography>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={pricingData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="productCount" fill="#dc004e" name="Product Count" />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Product Feature Comparison Table */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Product Feature Comparison
              </Typography>
              <TableContainer component={Paper} sx={{ maxHeight: 400 }}>
                <Table stickyHeader>
                  <TableHead>
                    <TableRow>
                      <TableCell>Competitor</TableCell>
                      <TableCell>Product</TableCell>
                      <TableCell>Price</TableCell>
                      <TableCell>Age Range</TableCell>
                      <TableCell>Category</TableCell>
                      <TableCell>Features</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {filteredProducts.map((product, idx) => (
                      <TableRow key={idx}>
                        <TableCell>{product.competitor}</TableCell>
                        <TableCell>{product.name}</TableCell>
                        <TableCell>€{product.price.toFixed(2)}</TableCell>
                        <TableCell>{product.age_range}</TableCell>
                        <TableCell>
                          <Chip label={product.category} size="small" />
                        </TableCell>
                        <TableCell>
                          {product.features.slice(0, 3).map((f, i) => (
                            <Chip key={i} label={f} size="small" sx={{ mr: 0.5, mb: 0.5 }} />
                          ))}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Market Positioning */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Recent Price Changes
              </Typography>
              <TableContainer component={Paper}>
                <Table>
                  <TableHead>
                    <TableRow>
                      <TableCell>Competitor</TableCell>
                      <TableCell>Product</TableCell>
                      <TableCell>Price Change</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {priceChangeData.map((change, idx) => (
                      <TableRow key={idx}>
                        <TableCell>{change.competitor}</TableCell>
                        <TableCell>{change.product}</TableCell>
                        <TableCell>
                          <Chip 
                            label={`${change.change > 0 ? '+' : ''}${change.change.toFixed(1)}%`}
                            color={change.change > 0 ? 'error' : 'success'}
                            size="small"
                          />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
