import { useState, useEffect } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  TextField,
  Button,
  Switch,
  FormControlLabel,
  Grid,
  Divider,
  Alert,
  IconButton,
  InputAdornment,
} from '@mui/material';
import SaveIcon from '@mui/icons-material/Save';
import VisibilityIcon from '@mui/icons-material/Visibility';
import VisibilityOffIcon from '@mui/icons-material/VisibilityOff';

interface UserPreferences {
  emailNotifications: boolean;
  weeklyReports: boolean;
  monthlyReports: boolean;
  alertThreshold: number;
  apiKey: string;
}

export default function Settings() {
  const [preferences, setPreferences] = useState<UserPreferences>({
    emailNotifications: true,
    weeklyReports: true,
    monthlyReports: true,
    alertThreshold: 10,
    apiKey: '',
  });
  const [showApiKey, setShowApiKey] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    // Load preferences from localStorage
    const savedPrefs = localStorage.getItem('userPreferences');
    if (savedPrefs) {
      setPreferences(JSON.parse(savedPrefs));
    }
    
    // Load API key
    const apiKey = localStorage.getItem('apiKey');
    if (apiKey) {
      setPreferences(prev => ({ ...prev, apiKey }));
    }
  }, []);

  const handleSave = () => {
    // Save preferences to localStorage
    localStorage.setItem('userPreferences', JSON.stringify(preferences));
    
    // Save API key separately
    if (preferences.apiKey) {
      localStorage.setItem('apiKey', preferences.apiKey);
    }
    
    setSaved(true);
    setTimeout(() => setSaved(false), 3000);
  };

  const handlePreferenceChange = (key: keyof UserPreferences, value: any) => {
    setPreferences(prev => ({ ...prev, [key]: value }));
  };

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Settings
      </Typography>

      {saved && (
        <Alert severity="success" sx={{ mb: 3 }}>
          Settings saved successfully!
        </Alert>
      )}

      <Grid container spacing={3}>
        {/* User Preferences */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                User Preferences
              </Typography>
              <Divider sx={{ mb: 2 }} />
              
              <Box display="flex" flexDirection="column" gap={2}>
                <FormControlLabel
                  control={
                    <Switch
                      checked={preferences.emailNotifications}
                      onChange={(e) => handlePreferenceChange('emailNotifications', e.target.checked)}
                    />
                  }
                  label="Enable Email Notifications"
                />
                
                <FormControlLabel
                  control={
                    <Switch
                      checked={preferences.weeklyReports}
                      onChange={(e) => handlePreferenceChange('weeklyReports', e.target.checked)}
                    />
                  }
                  label="Receive Weekly Reports"
                />
                
                <FormControlLabel
                  control={
                    <Switch
                      checked={preferences.monthlyReports}
                      onChange={(e) => handlePreferenceChange('monthlyReports', e.target.checked)}
                    />
                  }
                  label="Receive Monthly Reports"
                />
                
                <TextField
                  type="number"
                  label="Price Change Alert Threshold (%)"
                  value={preferences.alertThreshold}
                  onChange={(e) => handlePreferenceChange('alertThreshold', Number(e.target.value))}
                  helperText="Get alerts when prices change by more than this percentage"
                  fullWidth
                />
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* API Configuration */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                API Configuration
              </Typography>
              <Divider sx={{ mb: 2 }} />
              
              <TextField
                fullWidth
                label="API Key"
                type={showApiKey ? 'text' : 'password'}
                value={preferences.apiKey}
                onChange={(e) => handlePreferenceChange('apiKey', e.target.value)}
                helperText="Your API key for accessing the Market Intelligence API"
                InputProps={{
                  endAdornment: (
                    <InputAdornment position="end">
                      <IconButton
                        onClick={() => setShowApiKey(!showApiKey)}
                        edge="end"
                      >
                        {showApiKey ? <VisibilityOffIcon /> : <VisibilityIcon />}
                      </IconButton>
                    </InputAdornment>
                  ),
                }}
              />
              
              <Alert severity="info" sx={{ mt: 2 }}>
                Your API key is stored locally in your browser and is used to authenticate requests to the backend API.
              </Alert>
            </CardContent>
          </Card>
        </Grid>

        {/* Email Notification Settings */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Email Notification Settings
              </Typography>
              <Divider sx={{ mb: 2 }} />
              
              <Grid container spacing={2}>
                <Grid item xs={12} md={6}>
                  <Typography variant="subtitle2" gutterBottom>
                    Notification Types
                  </Typography>
                  <Box display="flex" flexDirection="column" gap={1}>
                    <FormControlLabel
                      control={<Switch defaultChecked />}
                      label="Price Change Alerts"
                    />
                    <FormControlLabel
                      control={<Switch defaultChecked />}
                      label="New Competitor Detected"
                    />
                    <FormControlLabel
                      control={<Switch defaultChecked />}
                      label="Trending Topics"
                    />
                    <FormControlLabel
                      control={<Switch defaultChecked />}
                      label="High-Confidence Insights"
                    />
                  </Box>
                </Grid>
                
                <Grid item xs={12} md={6}>
                  <Typography variant="subtitle2" gutterBottom>
                    Delivery Schedule
                  </Typography>
                  <TextField
                    select
                    fullWidth
                    label="Alert Frequency"
                    defaultValue="immediate"
                    SelectProps={{ native: true }}
                  >
                    <option value="immediate">Immediate</option>
                    <option value="daily">Daily Digest</option>
                    <option value="weekly">Weekly Summary</option>
                  </TextField>
                  
                  <TextField
                    fullWidth
                    label="Email Address"
                    type="email"
                    defaultValue="user@buildlearn.com"
                    sx={{ mt: 2 }}
                    helperText="Where to send notifications"
                  />
                </Grid>
              </Grid>
            </CardContent>
          </Card>
        </Grid>

        {/* Save Button */}
        <Grid item xs={12}>
          <Box display="flex" justifyContent="flex-end">
            <Button
              variant="contained"
              size="large"
              startIcon={<SaveIcon />}
              onClick={handleSave}
            >
              Save Settings
            </Button>
          </Box>
        </Grid>
      </Grid>
    </Box>
  );
}
