import React from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App.jsx';
import { I18nProvider } from './i18n.jsx';
import { VoiceProvider } from './Voice.jsx';
import './styles.css';

createRoot(document.getElementById('root')).render(
  <I18nProvider><VoiceProvider><BrowserRouter><App /></BrowserRouter></VoiceProvider></I18nProvider>
);
