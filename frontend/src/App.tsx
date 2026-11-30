import HomePage from './pages/HomePage';
import { ToastProvider } from './components/ui/ToastProvider';

export default function App() {
  return <ToastProvider><HomePage /></ToastProvider>;
}
