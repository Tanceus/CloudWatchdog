import { Route, Routes } from "react-router-dom";
import { Overview } from "./pages/Overview";
import { ServiceDetail } from "./pages/ServiceDetail";
import { Services } from "./pages/Services";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Overview />} />
      <Route path="/services" element={<Services />} />
      <Route path="/services/:id" element={<ServiceDetail />} />
    </Routes>
  );
}
