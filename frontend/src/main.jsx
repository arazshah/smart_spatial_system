import React from "react";
import ReactDOM from "react-dom/client";
import "leaflet/dist/leaflet.css";
import Workbench from "./cartographic/Workbench";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <Workbench />
  </React.StrictMode>
);
