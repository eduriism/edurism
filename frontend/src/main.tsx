import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router';
import '@fontsource-variable/lexend';
// Noto covers scripts Lexend doesn't (Cyrillic, Greek extended, Arabic, Hebrew) (DECISIONS L5).
import '@fontsource/noto-sans/400.css';
import '@fontsource/noto-sans/700.css';
import '@fontsource/noto-sans-arabic/400.css';
import '@fontsource/noto-sans-arabic/700.css';
import '@fontsource/noto-sans-hebrew/400.css';
import '@fontsource/noto-sans-hebrew/700.css';
import 'katex/dist/katex.min.css';
import './index.css';
import { App } from './App';
import { ContentProvider } from './content/ContentProvider';
import { I18nProvider } from './i18n/I18nProvider';

const root = document.getElementById('root');
if (root === null) throw new Error('#root missing in index.html');

createRoot(root).render(
  <StrictMode>
    <BrowserRouter>
      <I18nProvider>
        <ContentProvider>
          <App />
        </ContentProvider>
      </I18nProvider>
    </BrowserRouter>
  </StrictMode>,
);
