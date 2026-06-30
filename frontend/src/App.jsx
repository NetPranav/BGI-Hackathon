import { Routes, Route } from 'react-router-dom';
import ProjectsDashboard from './components/ProjectsDashboard';
import ProjectReview from './components/ProjectReview';
import DashboardLayout from './components/DashboardLayout';

function App() {
  return (
    <Routes>
      <Route path="/" element={<ProjectsDashboard />} />
      <Route path="/project/:id" element={<ProjectReview />} />
      <Route path="/review/:id" element={<ProjectReview />} />
      <Route path="/live" element={<DashboardLayout />} />
    </Routes>
  );
}

export default App;
