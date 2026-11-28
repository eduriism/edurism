import { Layout } from './components/Layout';
import { AppRoutes } from './routes';
import { SessionProvider } from './state/session';

export function App() {
  return (
    <SessionProvider>
      <Layout>
        <AppRoutes />
      </Layout>
    </SessionProvider>
  );
}
