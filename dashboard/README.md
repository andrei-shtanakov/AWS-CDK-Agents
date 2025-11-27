# Market Intelligence Dashboard

React-based dashboard for the AI-Powered Market Intelligence Platform.

## Features

- **Overview Dashboard**: Key metrics and recent updates
- **Competitor Analysis**: Pricing comparisons, product features, and market positioning
- **Trend Exploration**: Time series graphs, word clouds, and category breakdowns
- **AI Insights**: Generated recommendations with confidence scores and supporting evidence
- **Reports**: Historical reports and custom report generation
- **System Health**: Agent status, data freshness, and system uptime monitoring
- **Settings**: User preferences, email notifications, and API configuration

## Tech Stack

- **React 18** with TypeScript
- **Material-UI (MUI)** for UI components
- **React Router** for navigation
- **Recharts** for data visualization
- **Axios** for API communication
- **date-fns** for date formatting
- **Vite** for fast development and building

## Getting Started

### Prerequisites

- Node.js 18+ and npm

### Installation

1. Install dependencies:
```bash
npm install
```

2. Create a `.env` file from the example:
```bash
cp .env.example .env
```

3. Update the API URL in `.env` to point to your backend API

### Development

Start the development server:
```bash
npm run dev
```

The dashboard will be available at `http://localhost:5173`

### Building for Production

Build the production bundle:
```bash
npm run build
```

The built files will be in the `dist` directory.

### Preview Production Build

Preview the production build locally:
```bash
npm run preview
```

## Configuration

### API Connection

The dashboard connects to the backend API using the URL specified in the `.env` file:

```
VITE_API_BASE_URL=http://localhost:3000/api
```

For production deployment, update this to your API Gateway URL.

### API Authentication

The dashboard uses API key authentication. Users can configure their API key in the Settings page, which is stored in the browser's localStorage.

## Deployment

### AWS Amplify (Recommended)

1. Connect your GitHub repository to AWS Amplify
2. Configure build settings:
   - Build command: `npm run build`
   - Output directory: `dist`
3. Add environment variables in Amplify console
4. Deploy

### Manual Deployment

1. Build the production bundle: `npm run build`
2. Upload the `dist` directory to your hosting service (S3, Netlify, Vercel, etc.)

## Project Structure

```
dashboard/
├── src/
│   ├── components/       # Reusable components
│   │   ├── Layout.tsx    # Main layout with navigation
│   │   └── FilterPanel.tsx
│   ├── pages/            # Page components
│   │   ├── Overview.tsx
│   │   ├── Competitors.tsx
│   │   ├── Trends.tsx
│   │   ├── Insights.tsx
│   │   ├── Reports.tsx
│   │   ├── Settings.tsx
│   │   └── SystemHealth.tsx
│   ├── services/         # API services
│   │   └── api.ts
│   ├── App.tsx           # Main app component with routing
│   └── main.tsx          # Entry point
├── public/               # Static assets
└── package.json
```

## Available Scripts

- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm run preview` - Preview production build
- `npm run lint` - Run ESLint

## Browser Support

- Chrome (latest)
- Firefox (latest)
- Safari (latest)
- Edge (latest)

## License

Proprietary - BuildLearn Innovations
