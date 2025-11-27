import { useState } from 'react';
import {
  Box,
  TextField,
  MenuItem,
  Grid,
  Button,
  Paper,
} from '@mui/material';
import { DatePicker } from '@mui/x-date-pickers/DatePicker';
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider';
import { AdapterDateFns } from '@mui/x-date-pickers/AdapterDateFns';

export interface FilterOptions {
  startDate: Date | null;
  endDate: Date | null;
  competitor: string;
  category: string;
  region: string;
}

interface FilterPanelProps {
  competitors?: string[];
  categories?: string[];
  regions?: string[];
  onFilterChange: (filters: FilterOptions) => void;
}

const DEFAULT_REGIONS = ['All', 'DE', 'FR', 'UK', 'NL', 'ES', 'IT'];

export default function FilterPanel({
  competitors = [],
  categories = [],
  regions = DEFAULT_REGIONS,
  onFilterChange,
}: FilterPanelProps) {
  const [filters, setFilters] = useState<FilterOptions>({
    startDate: null,
    endDate: null,
    competitor: 'all',
    category: 'all',
    region: 'All',
  });

  const handleFilterChange = (key: keyof FilterOptions, value: any) => {
    const newFilters = { ...filters, [key]: value };
    setFilters(newFilters);
    onFilterChange(newFilters);
  };

  const handleReset = () => {
    const resetFilters: FilterOptions = {
      startDate: null,
      endDate: null,
      competitor: 'all',
      category: 'all',
      region: 'All',
    };
    setFilters(resetFilters);
    onFilterChange(resetFilters);
  };

  return (
    <Paper sx={{ p: 2, mb: 3 }}>
      <LocalizationProvider dateAdapter={AdapterDateFns}>
        <Grid container spacing={2} alignItems="center">
          <Grid item xs={12} sm={6} md={3}>
            <DatePicker
              label="Start Date"
              value={filters.startDate}
              onChange={(date) => handleFilterChange('startDate', date)}
              slotProps={{ textField: { fullWidth: true, size: 'small' } }}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <DatePicker
              label="End Date"
              value={filters.endDate}
              onChange={(date) => handleFilterChange('endDate', date)}
              slotProps={{ textField: { fullWidth: true, size: 'small' } }}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={2}>
            <TextField
              select
              fullWidth
              size="small"
              label="Competitor"
              value={filters.competitor}
              onChange={(e) => handleFilterChange('competitor', e.target.value)}
            >
              <MenuItem value="all">All Competitors</MenuItem>
              {competitors.map((comp) => (
                <MenuItem key={comp} value={comp}>
                  {comp}
                </MenuItem>
              ))}
            </TextField>
          </Grid>
          <Grid item xs={12} sm={6} md={2}>
            <TextField
              select
              fullWidth
              size="small"
              label="Category"
              value={filters.category}
              onChange={(e) => handleFilterChange('category', e.target.value)}
            >
              <MenuItem value="all">All Categories</MenuItem>
              {categories.map((cat) => (
                <MenuItem key={cat} value={cat}>
                  {cat}
                </MenuItem>
              ))}
            </TextField>
          </Grid>
          <Grid item xs={12} sm={6} md={2}>
            <TextField
              select
              fullWidth
              size="small"
              label="Region"
              value={filters.region}
              onChange={(e) => handleFilterChange('region', e.target.value)}
            >
              {regions.map((region) => (
                <MenuItem key={region} value={region}>
                  {region}
                </MenuItem>
              ))}
            </TextField>
          </Grid>
          <Grid item xs={12} sm={6} md={12} display="flex" justifyContent="flex-end">
            <Button variant="outlined" onClick={handleReset}>
              Reset Filters
            </Button>
          </Grid>
        </Grid>
      </LocalizationProvider>
    </Paper>
  );
}
