/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";
import "./preflight.css";
createRoot(document.getElementById("root")).render(<App />);
