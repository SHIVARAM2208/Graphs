import React, { useState } from 'react';
import '@/App.css';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import RoutingDashboard from './components/RoutingDashboard';

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<RoutingDashboard />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;
