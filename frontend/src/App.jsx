import { startTransition, useEffect, useMemo, useRef, useState } from "react";
import QrScanner from "qr-scanner";
import { API_BASE, apiFetch, downloadFile } from "./api.js";

const EMPTY_REGISTER_FORM = {
  registration_no: "",
  vehicle_type_id: "",
  owner_cid: "",
  mobile_number: "",
  fuel_type: "",
};

const EMPTY_LOOKUP_FORM = {
  registration_no: "",
  vehicle_type_id: "",
  owner_cid: "",
};

const EMPTY_LOGIN = { username: "", password: "", otp_code: "" };

const EMPTY_CREATE_USER = {
  username: "",
  full_name: "",
  citizen_id: "",
  mobile_number: "",
  email: "",
  role: "depot_distributor",
  depot_code: "",
  company_registration_no: "",
};

const EMPTY_SETTINGS = {
  quota_cycle_days: 7,
  quota_anchor_date: "2026-01-01",
  anomaly_window_minutes: 180,
  anomaly_distance_km: 80,
  abnormal_frequency_threshold: 3,
  default_initial_password: "",
};

const emptyVehicleTypeDraft = {
  name: "",
  identifier: "",
  fuel_type: "",
  quota_litres: 0,
  is_active: true,
};

function App() {
  const [vehicleTypes, setVehicleTypes] = useState([]);
  const [registerForm, setRegisterForm] = useState(EMPTY_REGISTER_FORM);
  const [lookupForm, setLookupForm] = useState(EMPTY_LOOKUP_FORM);
  const [loginForm, setLoginForm] = useState(EMPTY_LOGIN);
  const [registerResult, setRegisterResult] = useState(null);
  const [lookupResult, setLookupResult] = useState(null);
  const [token, setToken] = useState(localStorage.getItem("nfdms_token") || "");
  const [user, setUser] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [settings, setSettings] = useState(EMPTY_SETTINGS);
  const [users, setUsers] = useState([]);
  const [referenceData, setReferenceData] = useState({ depots: [], companies: [] });
  const [monitoring, setMonitoring] = useState(null);
  const [masterTableDrafts, setMasterTableDrafts] = useState({});
  const [createUserForm, setCreateUserForm] = useState(EMPTY_CREATE_USER);
  const [bulkPreview, setBulkPreview] = useState(null);
  const [bulkFile, setBulkFile] = useState(null);
  const [newVehicleType, setNewVehicleType] = useState(emptyVehicleTypeDraft);
  const [scanInput, setScanInput] = useState("");
  const [scanResult, setScanResult] = useState(null);
  const [isScannerOpen, setIsScannerOpen] = useState(false);
  const [scannerStatus, setScannerStatus] = useState("");
  const [reports, setReports] = useState(null);
  const [refuelLitres, setRefuelLitres] = useState("");
  const [disputeText, setDisputeText] = useState("");
  const scannerVideoRef = useRef(null);
  const qrScannerRef = useRef(null);
  const captureInputRef = useRef(null);

  const roleLabel = useMemo(() => {
    const labels = {
      super_admin: "Super Admin",
      company_admin: "Company Admin",
      depot_distributor: "Depot Distributor",
      monitoring_user: "Monitoring User",
    };
    return user ? labels[user.role] : "";
  }, [user]);

  const canUseLiveScanner = useMemo(() => {
    if (typeof window === "undefined") {
      return false;
    }
    return (
      window.isSecureContext ||
      window.location.hostname === "localhost" ||
      window.location.hostname === "127.0.0.1"
    );
  }, []);

  useEffect(() => {
    loadVehicleTypes();
  }, []);

  useEffect(() => {
    if (!token) {
      setUser(null);
      return;
    }

    apiFetch("/api/auth/me", { token })
      .then((profile) => {
        setUser(profile);
      })
      .catch(() => {
        localStorage.removeItem("nfdms_token");
        setToken("");
        setUser(null);
      });
  }, [token]);

  useEffect(() => {
    if (!user || !token) {
      return;
    }

    const loaders = [apiFetch("/api/monitoring/dashboard", { token }).catch(() => null)];
    if (user.role === "super_admin") {
      loaders.push(apiFetch("/api/admin/master-table", { token }));
      loaders.push(apiFetch("/api/admin/settings", { token }));
      loaders.push(apiFetch("/api/admin/users", { token }));
      loaders.push(apiFetch("/api/admin/reference-data", { token }));
    } else if (user.role === "company_admin") {
      loaders.push(Promise.resolve(null));
      loaders.push(Promise.resolve(null));
      loaders.push(apiFetch("/api/admin/users", { token }));
      loaders.push(apiFetch("/api/admin/reference-data", { token }));
    } else if (user.role === "depot_distributor") {
      loaders.push(Promise.resolve(null));
      loaders.push(Promise.resolve(null));
      loaders.push(Promise.resolve(null));
      loaders.push(Promise.resolve(null));
      loaders.push(apiFetch("/api/distributor/reports", { token }).catch(() => null));
    } else {
      loaders.push(Promise.resolve(null));
      loaders.push(Promise.resolve(null));
      loaders.push(Promise.resolve(null));
      loaders.push(Promise.resolve(null));
    }

    Promise.all(loaders)
      .then((results) => {
        startTransition(() => {
          setMonitoring(results[0]);
          if (user.role === "super_admin") {
            setVehicleTypes(results[1] || []);
            setSettings({ ...EMPTY_SETTINGS, ...(results[2] || {}) });
            setUsers(results[3] || []);
            setReferenceData(results[4] || { depots: [], companies: [] });
          }
          if (user.role === "company_admin") {
            setUsers(results[3] || []);
            setReferenceData(results[4] || { depots: [], companies: [] });
          }
          if (user.role === "depot_distributor") {
            setReports(results[5] || null);
          }
        });
      })
      .catch((loadError) => {
        setError(loadError.message);
      });
  }, [token, user]);

  async function loadVehicleTypes() {
    try {
      const result = await apiFetch("/api/public/vehicle-types");
      setVehicleTypes(result);
      if (!registerForm.vehicle_type_id && result.length > 0) {
        setRegisterForm((previous) => ({
          ...previous,
          vehicle_type_id: result[0].id,
          fuel_type: result[0].fuel_type,
        }));
        setLookupForm((previous) => ({ ...previous, vehicle_type_id: result[0].id }));
      }
    } catch (loadError) {
      setError(loadError.message);
    }
  }

  function handleFormChange(setter, key, value) {
    setter((previous) => ({ ...previous, [key]: value }));
  }

  function stopLiveScanner() {
    if (qrScannerRef.current) {
      qrScannerRef.current.stop();
      qrScannerRef.current.destroy();
      qrScannerRef.current = null;
    }
    setIsScannerOpen(false);
    setScannerStatus("");
  }

  async function validateScannedPayload(qrRaw, successMessage = "QR validated and vehicle record loaded.") {
    const result = await apiFetch("/api/distributor/scan", {
      token,
      method: "POST",
      body: { qr_raw: qrRaw },
    });
    setScanResult(result);
    setScanInput(qrRaw);
    setMessage(successMessage);
    return result;
  }

  async function handleRegisterVehicle(event) {
    event.preventDefault();
    clearStatus();
    try {
      const result = await apiFetch("/api/public/register-vehicle", {
        method: "POST",
        body: registerForm,
      });
      setRegisterResult(result);
      setLookupForm({
        registration_no: result.vehicle.registration_no,
        vehicle_type_id: registerForm.vehicle_type_id,
        owner_cid: registerForm.owner_cid,
      });
      setMessage("Vehicle registered and QR code generated.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleLookupVehicle(event) {
    event.preventDefault();
    clearStatus();
    try {
      const result = await apiFetch("/api/public/lookup-vehicle", {
        method: "POST",
        body: lookupForm,
      });
      setLookupResult(result);
      setMessage("Vehicle quota and history loaded.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleCreateDispute(event) {
    event.preventDefault();
    clearStatus();
    if (!lookupResult) {
      setError("Look up a vehicle before raising a dispute.");
      return;
    }
    try {
      await apiFetch("/api/public/disputes", {
        method: "POST",
        body: {
          unique_vehicle_id: lookupResult.vehicle.unique_vehicle_id,
          owner_cid: lookupForm.owner_cid,
          description: disputeText,
        },
      });
      setDisputeText("");
      setMessage("Dispute submitted for administrative review.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleLogin(event) {
    event.preventDefault();
    clearStatus();
    try {
      const result = await apiFetch("/api/auth/login", {
        method: "POST",
        body: loginForm,
      });
      localStorage.setItem("nfdms_token", result.access_token);
      setToken(result.access_token);
      setUser(result.user);
      setLoginForm(EMPTY_LOGIN);
      setMessage("Authentication successful.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handlePasswordChange(event) {
    event.preventDefault();
    clearStatus();
    const currentPassword = window.prompt("Current password");
    const newPassword = window.prompt("New password");
    if (!currentPassword || !newPassword) {
      return;
    }
    try {
      await apiFetch("/api/auth/change-password", {
        token,
        method: "POST",
        body: { current_password: currentPassword, new_password: newPassword },
      });
      setMessage("Password changed. You can continue with the dashboard.");
      const profile = await apiFetch("/api/auth/me", { token });
      setUser(profile);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleScan(event) {
    event.preventDefault();
    clearStatus();
    try {
      await validateScannedPayload(scanInput);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleRefuel(event) {
    event.preventDefault();
    clearStatus();
    try {
      const result = await apiFetch("/api/distributor/refuel", {
        token,
        method: "POST",
        body: { qr_raw: scanInput, litres_dispensed: Number(refuelLitres) },
      });
      setScanResult((previous) =>
        previous
          ? {
              ...previous,
              quota: result.quota,
              recent_transactions: [result.transaction, ...(previous.recent_transactions || [])].slice(0, 5),
            }
          : previous,
      );
      setReports(await apiFetch("/api/distributor/reports", { token }));
      setRefuelLitres("");
      setMessage("Fuel transaction recorded.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleBarcodeFile(event) {
    clearStatus();
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    try {
      setScannerStatus("Processing selected image...");
      const result = await QrScanner.scanImage(file, {
        returnDetailedScanResult: true,
      });
      const qrRaw = typeof result === "string" ? result : result?.data;
      if (!qrRaw) {
        throw new Error("No QR code detected in the selected image.");
      }
      await validateScannedPayload(qrRaw, "QR value extracted from the image and validated.");
    } catch (scanError) {
      setError(scanError.message);
    } finally {
      setScannerStatus("");
      event.target.value = "";
    }
  }

  async function handleOpenScanner() {
    clearStatus();
    if (!canUseLiveScanner) {
      setError(
        "Live camera scanning requires HTTPS or localhost. When using the laptop IP on a phone over plain HTTP, use 'Capture QR Image' instead or serve the app over HTTPS.",
      );
      return;
    }

    try {
      const hasCamera = await QrScanner.hasCamera();
      if (!hasCamera) {
        throw new Error("No camera was detected on this device.");
      }
      setIsScannerOpen(true);
      setScannerStatus("Requesting camera access...");
    } catch (scannerError) {
      setError(scannerError.message);
    }
  }

  function handleOpenCapturePicker() {
    clearStatus();
    setScannerStatus("Choose a saved QR image or take a clear photo of the QR code.");
    captureInputRef.current?.click();
  }

  useEffect(() => {
    if (!isScannerOpen || !scannerVideoRef.current) {
      return undefined;
    }

    let isCancelled = false;
    const scanner = new QrScanner(
      scannerVideoRef.current,
      async (result) => {
        const qrRaw = typeof result === "string" ? result : result?.data;
        if (!qrRaw || isCancelled) {
          return;
        }
        stopLiveScanner();
        clearStatus();
        setScannerStatus("QR code captured. Validating...");
        try {
          await validateScannedPayload(qrRaw, "QR code captured from the camera and validated.");
        } catch (scannerError) {
          setError(scannerError.message);
        }
      },
      {
        preferredCamera: "environment",
        maxScansPerSecond: 8,
        returnDetailedScanResult: true,
        highlightScanRegion: true,
        highlightCodeOutline: true,
      },
    );

    qrScannerRef.current = scanner;

    scanner
      .start()
      .then(() => {
        if (!isCancelled) {
          setScannerStatus("Camera is live. Point it at the QR code.");
        }
      })
      .catch((scannerError) => {
        if (!isCancelled) {
          stopLiveScanner();
          setError(scannerError.message || "Unable to start the camera scanner.");
        }
      });

    return () => {
      isCancelled = true;
      if (qrScannerRef.current === scanner) {
        qrScannerRef.current.stop();
        qrScannerRef.current.destroy();
        qrScannerRef.current = null;
      }
    };
  }, [isScannerOpen, token]);

  async function handleTemplateDownload() {
    clearStatus();
    try {
      const blob = await downloadFile("/api/admin/bulk-template", token);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "nfdms-distributor-template.xlsx";
      link.click();
      URL.revokeObjectURL(url);
    } catch (downloadError) {
      setError(downloadError.message);
    }
  }

  async function handleBulkImport(commit) {
    clearStatus();
    if (!bulkFile) {
      setError("Choose an Excel workbook generated from the template before continuing.");
      return;
    }
    const formData = new FormData();
    formData.append("file", bulkFile);
    formData.append("commit", String(commit));
    try {
      const result = await apiFetch("/api/admin/bulk-import", {
        token,
        method: "POST",
        body: formData,
      });
      setBulkPreview(result);
      if (commit) {
        setUsers(await apiFetch("/api/admin/users", { token }));
        setMessage(`Bulk import created ${result.created} users.`);
      }
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleCreateUser(event) {
    event.preventDefault();
    clearStatus();
    try {
      await apiFetch("/api/admin/users", {
        token,
        method: "POST",
        body: createUserForm,
      });
      setUsers(await apiFetch("/api/admin/users", { token }));
      setCreateUserForm(EMPTY_CREATE_USER);
      setMessage("User account created with the current default initial password.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleSettingsSave(event) {
    event.preventDefault();
    clearStatus();
    try {
      const result = await apiFetch("/api/admin/settings", {
        token,
        method: "PUT",
        body: settings,
      });
      setSettings({ ...EMPTY_SETTINGS, ...result });
      setMessage("System settings updated.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleVehicleTypeCreate(event) {
    event.preventDefault();
    clearStatus();
    try {
      await apiFetch("/api/admin/master-table", {
        token,
        method: "POST",
        body: newVehicleType,
      });
      setVehicleTypes(await apiFetch("/api/admin/master-table", { token }));
      setNewVehicleType(emptyVehicleTypeDraft);
      setMessage("Vehicle type added to the master table.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleVehicleTypeUpdate(vehicleTypeId, fallbackRecord) {
    clearStatus();
    try {
      await apiFetch(`/api/admin/master-table/${vehicleTypeId}`, {
        token,
        method: "PUT",
        body: masterTableDrafts[vehicleTypeId] || fallbackRecord,
      });
      const refreshed = await apiFetch("/api/admin/master-table", { token });
      setVehicleTypes(refreshed);
      setMasterTableDrafts((previous) => {
        const next = { ...previous };
        delete next[vehicleTypeId];
        return next;
      });
      setMessage("Master table record updated.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleBlockVehicle(flagId) {
    clearStatus();
    try {
      await apiFetch(`/api/flags/${flagId}/block`, {
        token,
        method: "POST",
      });
      setMonitoring(await apiFetch("/api/monitoring/dashboard", { token }));
      setMessage("Vehicle blocked pending investigation.");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  function clearStatus() {
    setMessage("");
    setError("");
  }

  function logout() {
    localStorage.removeItem("nfdms_token");
    setToken("");
    setUser(null);
    setMonitoring(null);
    setUsers([]);
    setReports(null);
    setScanResult(null);
    setMessage("You have been signed out.");
  }

  return (
    <div className="app-shell">
      <div className="ambient ambient-left" />
      <div className="ambient ambient-right" />
      <div className="ambient ambient-center" />
      <header className="hero">
        <div className="hero-copy-block">
          <div className="top-ribbon">
            <span className="top-ribbon-label">NFDMS</span>
            <span className="top-ribbon-text">National fuel distribution, quota control, and mobile depot operations.</span>
          </div>
          <p className="eyebrow">National Fuel Distribution Management System</p>
          <h1>Public QR access and distributor controls in a calmer, faster glass-first interface.</h1>
          <p className="hero-copy">
            Generate a signed vehicle pass, validate quota usage, process refueling, and monitor depot health from
            one responsive system built around the SRS v2 Unique Vehicle ID model.
          </p>
          <div className="hero-badges">
            <span className="glass-pill">Public QR issuance</span>
            <span className="glass-pill">Distributor mobile workflow</span>
            <span className="glass-pill">Monitoring dashboards</span>
          </div>
        </div>
        <div className="hero-panel hero-panel-primary">
          <div className="hero-panel-header">
            <span className="status-dot" />
            <span className="hero-panel-title">Live Deployment Surface</span>
          </div>
          <div className="hero-stat-grid">
            <div className="hero-stat-card">
              <span>Frontend</span>
              <strong>React 19</strong>
            </div>
            <div className="hero-stat-card">
              <span>Backend</span>
              <strong>FastAPI</strong>
            </div>
            <div className="hero-stat-card">
              <span>Database</span>
              <strong>PostgreSQL 18</strong>
            </div>
            <div className="hero-stat-card">
              <span>API</span>
              <strong>{API_BASE || "Same origin"}</strong>
            </div>
          </div>
          {user ? (
            <>
              <p className="hero-user">{user.full_name}</p>
              <p className="hero-role">{roleLabel}</p>
              <div className="hero-actions">
                <button className="ghost-button" onClick={handlePasswordChange}>
                  Change Password
                </button>
                <button className="primary-button" onClick={logout}>
                  Sign Out
                </button>
              </div>
            </>
          ) : (
            <p className="hero-panel-note">
              Vehicle owners can generate a QR pass without logging in. Distributor and monitoring access remains role
              controlled.
            </p>
          )}
        </div>
      </header>

      {message ? <div className="notice success">{message}</div> : null}
      {error ? <div className="notice error">{error}</div> : null}

      {!user ? (
        <main className="landing-grid">
          <section className="panel panel-public">
            <SectionHeader
              kicker="Public Portal"
              title="Register a vehicle, generate its QR pass, and inspect live quota history."
            />
            <form className="stack-form" onSubmit={handleRegisterVehicle}>
              <div className="grid two">
                <Field
                  label="Registration Number"
                  value={registerForm.registration_no}
                  onChange={(value) => handleFormChange(setRegisterForm, "registration_no", value)}
                />
                <SelectField
                  label="Vehicle Type"
                  value={registerForm.vehicle_type_id}
                  options={vehicleTypes.map((type) => ({ value: type.id, label: `${type.name} (${type.identifier})` }))}
                  onChange={(value) => {
                    const selected = vehicleTypes.find((item) => item.id === value);
                    setRegisterForm((previous) => ({
                      ...previous,
                      vehicle_type_id: value,
                      fuel_type: selected?.fuel_type ?? previous.fuel_type,
                    }));
                    setLookupForm((previous) => ({ ...previous, vehicle_type_id: value }));
                  }}
                />
                <Field
                  label="Owner CID"
                  value={registerForm.owner_cid}
                  onChange={(value) => handleFormChange(setRegisterForm, "owner_cid", value)}
                />
                <Field
                  label="Mobile Number"
                  value={registerForm.mobile_number}
                  onChange={(value) => handleFormChange(setRegisterForm, "mobile_number", value)}
                />
                <Field
                  label="Fuel Type"
                  value={registerForm.fuel_type}
                  onChange={(value) => handleFormChange(setRegisterForm, "fuel_type", value)}
                />
              </div>
              <button className="primary-button" type="submit">
                Generate QR Pass
              </button>
            </form>

            {registerResult ? (
              <div className="result-card">
                <div className="qr-block">
                  <img src={registerResult.qr_image} alt="Vehicle QR pass" />
                  <div>
                    <h3>{registerResult.vehicle.unique_vehicle_id}</h3>
                    <p>{registerResult.vehicle.registration_no}</p>
                    <p>{registerResult.vehicle.vehicle_type}</p>
                    <p>Remaining quota: {Number(registerResult.quota.quota_remaining).toFixed(2)} L</p>
                  </div>
                </div>
                <label className="field-label" htmlFor="qr_raw">
                  Signed QR Payload
                </label>
                <textarea id="qr_raw" className="code-area" readOnly value={registerResult.qr_raw} />
              </div>
            ) : null}

            <div className="divider" />

            <SectionHeader
              kicker="Quota Lookup"
              title="Query remaining quota, last refueling records, and any suspicious activity."
            />
            <form className="stack-form" onSubmit={handleLookupVehicle}>
              <div className="grid two">
                <Field
                  label="Registration Number"
                  value={lookupForm.registration_no}
                  onChange={(value) => handleFormChange(setLookupForm, "registration_no", value)}
                />
                <SelectField
                  label="Vehicle Type"
                  value={lookupForm.vehicle_type_id}
                  options={vehicleTypes.map((type) => ({ value: type.id, label: `${type.name} (${type.identifier})` }))}
                  onChange={(value) => handleFormChange(setLookupForm, "vehicle_type_id", value)}
                />
                <Field
                  label="Owner CID"
                  value={lookupForm.owner_cid}
                  onChange={(value) => handleFormChange(setLookupForm, "owner_cid", value)}
                />
              </div>
              <button className="ghost-button" type="submit">
                View Quota
              </button>
            </form>

            {lookupResult ? (
              <div className="lookup-layout">
                <div className="result-card">
                  <h3>{lookupResult.vehicle.unique_vehicle_id}</h3>
                  <p>
                    {lookupResult.vehicle.registration_no} · {lookupResult.vehicle.vehicle_type_name}
                  </p>
                  <div className="metric-grid">
                    <MetricCard label="Allocated" value={`${Number(lookupResult.quota.quota_allocated).toFixed(2)} L`} />
                    <MetricCard label="Used" value={`${Number(lookupResult.quota.quota_used).toFixed(2)} L`} />
                    <MetricCard label="Remaining" value={`${Number(lookupResult.quota.quota_remaining).toFixed(2)} L`} />
                  </div>
                </div>
                <div className="result-card">
                  <h3>Refueling History</h3>
                  <SimpleTable
                    headers={["Timestamp", "Depot", "Litres", "Remaining"]}
                    rows={(lookupResult.history || []).map((item) => [
                      new Date(item.occurred_at).toLocaleString(),
                      `${item.depot_name} (${item.depot_code})`,
                      `${Number(item.litres_dispensed).toFixed(2)} L`,
                      `${Number(item.remaining_after).toFixed(2)} L`,
                    ])}
                    emptyMessage="No refueling transactions recorded yet."
                  />
                </div>
                <div className="result-card">
                  <h3>Flags & Dispute</h3>
                  <SimpleTable
                    headers={["Severity", "Type", "Status", "Created"]}
                    rows={(lookupResult.flags || []).map((item) => [
                      item.severity,
                      item.flag_type,
                      item.status,
                      new Date(item.created_at).toLocaleString(),
                    ])}
                    emptyMessage="No suspicious incidents detected."
                  />
                  <form className="stack-form" onSubmit={handleCreateDispute}>
                    <label className="field-label" htmlFor="dispute_text">
                      Raise a dispute
                    </label>
                    <textarea
                      id="dispute_text"
                      className="textarea"
                      value={disputeText}
                      onChange={(event) => setDisputeText(event.target.value)}
                      placeholder="Describe why you believe quota usage was unauthorized."
                    />
                    <button className="primary-button" type="submit">
                      Submit Dispute
                    </button>
                  </form>
                </div>
              </div>
            ) : null}
          </section>

          <section className="panel panel-auth">
            <SectionHeader kicker="Secure Access" title="Role-based sign in for distributors, company admins, and monitoring users." />
            <form className="stack-form" onSubmit={handleLogin}>
              <Field
                label="Username"
                value={loginForm.username}
                onChange={(value) => handleFormChange(setLoginForm, "username", value)}
              />
              <Field
                label="Password"
                type="password"
                value={loginForm.password}
                onChange={(value) => handleFormChange(setLoginForm, "password", value)}
              />
              <Field
                label="MFA Code"
                value={loginForm.otp_code}
                onChange={(value) => handleFormChange(setLoginForm, "otp_code", value)}
                placeholder="Optional unless MFA is enabled"
              />
              <button className="primary-button" type="submit">
                Sign In
              </button>
            </form>
            <div className="callout">
              <h3>Seeded demo accounts</h3>
              <p>`superadmin`, `bnfc_admin`, `thimphu_operator`, `monitor1`</p>
              <p>Use the configured default initial password from the backend environment.</p>
            </div>
          </section>
        </main>
      ) : (
        <main className="dashboard-stack">
          {user.force_password_change ? (
            <div className="notice warning">
              This account still has the default initial password. Change it before using the rest of the system.
            </div>
          ) : null}

          {user.role === "depot_distributor" ? (
            <section className="panel">
              <SectionHeader kicker="Distributor Workspace" title="Validate QR payloads, dispense fuel, and monitor the depot workload." />
              <div className="grid two">
                <div className="result-card">
                  <form className="stack-form" onSubmit={handleScan}>
                    <label className="field-label" htmlFor="scan_input">
                      Signed QR payload
                    </label>
                    <textarea
                      id="scan_input"
                      className="code-area"
                      value={scanInput}
                      onChange={(event) => setScanInput(event.target.value)}
                      placeholder="Paste the QR raw payload here or extract it from an image."
                    />
                    {isScannerOpen ? (
                      <div className="scanner-panel">
                        <div className="scanner-frame">
                          <video className="scanner-video" ref={scannerVideoRef} muted playsInline />
                          <div className="scanner-overlay">
                            <span>Align the QR code inside the frame</span>
                          </div>
                        </div>
                        <p className="scanner-status">{scannerStatus}</p>
                      </div>
                    ) : (
                      <p className="scanner-help">
                        Use the live scanner on `localhost` or HTTPS. On a phone opened via the laptop IP over plain
                        HTTP, use “Capture QR Image” to take a photo and decode it.
                      </p>
                    )}
                    <input
                      ref={captureInputRef}
                      className="visually-hidden-file-input"
                      type="file"
                      accept="image/*,.heic,.heif,.jpg,.jpeg,.png"
                      capture="environment"
                      onChange={handleBarcodeFile}
                    />
                    <div className="inline-actions">
                      <button className="primary-button" type="submit">
                        Validate QR
                      </button>
                      {isScannerOpen ? (
                        <button className="ghost-button" type="button" onClick={stopLiveScanner}>
                          Stop Camera
                        </button>
                      ) : (
                        <button
                          className="secondary-button"
                          type="button"
                          onClick={handleOpenScanner}
                          disabled={!canUseLiveScanner}
                        >
                          Start Camera Scanner
                        </button>
                      )}
                      <button className="upload-button" type="button" onClick={handleOpenCapturePicker}>
                        Capture QR Image
                      </button>
                    </div>
                  </form>
                  {scanResult ? (
                    <div className="scan-summary">
                      <h3>{scanResult.vehicle.unique_vehicle_id}</h3>
                      <p>
                        {scanResult.vehicle.registration_no} · {scanResult.vehicle.vehicle_type_name}
                      </p>
                      <div className="metric-grid">
                        <MetricCard label="Remaining" value={`${Number(scanResult.quota.quota_remaining).toFixed(2)} L`} />
                        <MetricCard label="Used" value={`${Number(scanResult.quota.quota_used).toFixed(2)} L`} />
                        <MetricCard label="Quota" value={`${Number(scanResult.quota.quota_allocated).toFixed(2)} L`} />
                      </div>
                    </div>
                  ) : null}
                </div>

                <div className="result-card">
                  <form className="stack-form" onSubmit={handleRefuel}>
                    <Field
                      label="Litres Dispensed"
                      value={refuelLitres}
                      onChange={setRefuelLitres}
                      type="number"
                      step="0.01"
                      placeholder="0.00"
                    />
                    <button className="primary-button" type="submit">
                      Record Refueling
                    </button>
                  </form>
                  {reports ? (
                    <div className="metric-grid">
                      <MetricCard label="Daily Txns" value={reports.daily.transaction_count} />
                      <MetricCard label="Daily Litres" value={`${Number(reports.daily.litres_dispensed).toFixed(2)} L`} />
                      <MetricCard label="Weekly Txns" value={reports.weekly.transaction_count} />
                      <MetricCard label="Weekly Litres" value={`${Number(reports.weekly.litres_dispensed).toFixed(2)} L`} />
                    </div>
                  ) : null}
                </div>
              </div>
            </section>
          ) : null}

          {user.role === "super_admin" ? (
            <>
              <section className="panel">
                <SectionHeader kicker="Master Table" title="Control vehicle types, identifiers, fuel types, and quota liters directly." />
                <div className="table-stack">
                  {(vehicleTypes || []).map((item) => (
                    <div className="editable-row" key={item.id}>
                      <input
                        value={(masterTableDrafts[item.id] || item).name}
                        onChange={(event) =>
                          setMasterTableDrafts((previous) => ({
                            ...previous,
                            [item.id]: { ...(previous[item.id] || item), name: event.target.value },
                          }))
                        }
                      />
                      <input
                        value={(masterTableDrafts[item.id] || item).identifier}
                        onChange={(event) =>
                          setMasterTableDrafts((previous) => ({
                            ...previous,
                            [item.id]: { ...(previous[item.id] || item), identifier: event.target.value },
                          }))
                        }
                      />
                      <input
                        value={(masterTableDrafts[item.id] || item).fuel_type}
                        onChange={(event) =>
                          setMasterTableDrafts((previous) => ({
                            ...previous,
                            [item.id]: { ...(previous[item.id] || item), fuel_type: event.target.value },
                          }))
                        }
                      />
                      <input
                        type="number"
                        step="0.01"
                        value={(masterTableDrafts[item.id] || item).quota_litres}
                        onChange={(event) =>
                          setMasterTableDrafts((previous) => ({
                            ...previous,
                            [item.id]: {
                              ...(previous[item.id] || item),
                              quota_litres: Number(event.target.value),
                            },
                          }))
                        }
                      />
                      <label className="checkbox-inline">
                        <input
                          type="checkbox"
                          checked={(masterTableDrafts[item.id] || item).is_active}
                          onChange={(event) =>
                            setMasterTableDrafts((previous) => ({
                              ...previous,
                              [item.id]: {
                                ...(previous[item.id] || item),
                                is_active: event.target.checked,
                              },
                            }))
                          }
                        />
                        Active
                      </label>
                      <button className="ghost-button" onClick={() => handleVehicleTypeUpdate(item.id, item)}>
                        Save
                      </button>
                    </div>
                  ))}
                </div>
                <form className="stack-form compact" onSubmit={handleVehicleTypeCreate}>
                  <div className="grid five">
                    <Field
                      label="Name"
                      value={newVehicleType.name}
                      onChange={(value) => setNewVehicleType((previous) => ({ ...previous, name: value }))}
                    />
                    <Field
                      label="Identifier"
                      value={newVehicleType.identifier}
                      onChange={(value) => setNewVehicleType((previous) => ({ ...previous, identifier: value }))}
                    />
                    <Field
                      label="Fuel Type"
                      value={newVehicleType.fuel_type}
                      onChange={(value) => setNewVehicleType((previous) => ({ ...previous, fuel_type: value }))}
                    />
                    <Field
                      label="Quota Litres"
                      value={newVehicleType.quota_litres}
                      onChange={(value) =>
                        setNewVehicleType((previous) => ({ ...previous, quota_litres: Number(value) }))
                      }
                      type="number"
                    />
                    <button className="primary-button align-end" type="submit">
                      Add Type
                    </button>
                  </div>
                </form>
              </section>

              <section className="panel">
                <SectionHeader kicker="Core Settings" title="Tune quota cycle timing, anomaly thresholds, and the default initial password." />
                <form className="stack-form" onSubmit={handleSettingsSave}>
                  <div className="grid two">
                    <Field
                      label="Quota Cycle Days"
                      type="number"
                      value={settings.quota_cycle_days}
                      onChange={(value) => handleFormChange(setSettings, "quota_cycle_days", Number(value))}
                    />
                    <Field
                      label="Quota Anchor Date"
                      type="date"
                      value={settings.quota_anchor_date}
                      onChange={(value) => handleFormChange(setSettings, "quota_anchor_date", value)}
                    />
                    <Field
                      label="Anomaly Window Minutes"
                      type="number"
                      value={settings.anomaly_window_minutes}
                      onChange={(value) => handleFormChange(setSettings, "anomaly_window_minutes", Number(value))}
                    />
                    <Field
                      label="Anomaly Distance KM"
                      type="number"
                      value={settings.anomaly_distance_km}
                      onChange={(value) => handleFormChange(setSettings, "anomaly_distance_km", Number(value))}
                    />
                    <Field
                      label="Frequency Threshold / 24h"
                      type="number"
                      value={settings.abnormal_frequency_threshold}
                      onChange={(value) =>
                        handleFormChange(setSettings, "abnormal_frequency_threshold", Number(value))
                      }
                    />
                    <Field
                      label="New Default Initial Password"
                      type="password"
                      value={settings.default_initial_password}
                      onChange={(value) => handleFormChange(setSettings, "default_initial_password", value)}
                    />
                  </div>
                  <button className="primary-button" type="submit">
                    Save Settings
                  </button>
                </form>
              </section>
            </>
          ) : null}

          {(user.role === "super_admin" || user.role === "company_admin") && referenceData ? (
            <section className="panel">
              <SectionHeader kicker="User Administration" title="Create individual users or import depot operators from Excel." />
              <div className="grid two">
                <div className="result-card">
                  <form className="stack-form" onSubmit={handleCreateUser}>
                    <div className="grid two">
                      <Field
                        label="Username"
                        value={createUserForm.username}
                        onChange={(value) => handleFormChange(setCreateUserForm, "username", value)}
                      />
                      <Field
                        label="Full Name"
                        value={createUserForm.full_name}
                        onChange={(value) => handleFormChange(setCreateUserForm, "full_name", value)}
                      />
                      <Field
                        label="Citizen ID"
                        value={createUserForm.citizen_id}
                        onChange={(value) => handleFormChange(setCreateUserForm, "citizen_id", value)}
                      />
                      <Field
                        label="Mobile Number"
                        value={createUserForm.mobile_number}
                        onChange={(value) => handleFormChange(setCreateUserForm, "mobile_number", value)}
                      />
                      <Field
                        label="Email"
                        value={createUserForm.email}
                        onChange={(value) => handleFormChange(setCreateUserForm, "email", value)}
                      />
                      <SelectField
                        label="Role"
                        value={createUserForm.role}
                        options={
                          user.role === "super_admin"
                            ? [
                                { value: "company_admin", label: "Company Admin" },
                                { value: "depot_distributor", label: "Depot Distributor" },
                                { value: "monitoring_user", label: "Monitoring User" },
                              ]
                            : [{ value: "depot_distributor", label: "Depot Distributor" }]
                        }
                        onChange={(value) => handleFormChange(setCreateUserForm, "role", value)}
                      />
                      <SelectField
                        label="Depot Code"
                        value={createUserForm.depot_code}
                        options={[
                          { value: "", label: "Not applicable" },
                          ...referenceData.depots.map((depot) => ({
                            value: depot.code,
                            label: `${depot.code} · ${depot.name}`,
                          })),
                        ]}
                        onChange={(value) => handleFormChange(setCreateUserForm, "depot_code", value)}
                      />
                      <SelectField
                        label="Company"
                        value={createUserForm.company_registration_no}
                        options={[
                          { value: "", label: "Use depot scope / not applicable" },
                          ...referenceData.companies.map((company) => ({
                            value: company.registration_no,
                            label: `${company.registration_no} · ${company.name}`,
                          })),
                        ]}
                        onChange={(value) =>
                          handleFormChange(setCreateUserForm, "company_registration_no", value)
                        }
                      />
                    </div>
                    <button className="primary-button" type="submit">
                      Create User
                    </button>
                  </form>
                </div>

                <div className="result-card">
                  <form
                    className="stack-form"
                    onSubmit={(event) => {
                      event.preventDefault();
                      handleBulkImport(false);
                    }}
                  >
                    <label className="field-label upload-button">
                      <span>Upload Excel Template</span>
                      <input
                        name="bulk_file"
                        type="file"
                        accept=".xlsx"
                        onChange={(event) => setBulkFile(event.target.files?.[0] ?? null)}
                      />
                    </label>
                    <div className="inline-actions">
                      <button className="ghost-button" type="submit">
                        Preview Import
                      </button>
                      <button className="primary-button" type="button" onClick={handleTemplateDownload}>
                        Download Template
                      </button>
                    </div>
                    <button className="secondary-button" type="button" onClick={() => handleBulkImport(true)}>
                      Commit Valid Rows
                    </button>
                  </form>
                  {bulkPreview ? (
                    <div className="preview-card">
                      <p>
                        Processed: {bulkPreview.processed} · Valid: {bulkPreview.valid} · Invalid: {bulkPreview.invalid}
                      </p>
                      <SimpleTable
                        headers={["Row", "Username", "Status", "Errors"]}
                        rows={bulkPreview.preview.map((item) => [
                          item.row_number,
                          item.username,
                          item.status,
                          item.errors.join(" "),
                        ])}
                        emptyMessage="No preview data available."
                      />
                    </div>
                  ) : null}
                </div>
              </div>

              <div className="result-card">
                <h3>Current Users</h3>
                <SimpleTable
                  headers={["Username", "Name", "Role", "Company", "Depot", "Reset Required"]}
                  rows={(users || []).map((account) => [
                    account.username,
                    account.full_name,
                    account.role,
                    account.company_name ?? "—",
                    account.depot_code ? `${account.depot_code} · ${account.depot_name}` : "—",
                    account.force_password_change ? "Yes" : "No",
                  ])}
                  emptyMessage="No accounts found in the current scope."
                />
              </div>
            </section>
          ) : null}

          {monitoring ? (
            <section className="panel">
              <SectionHeader kicker="Monitoring & Strategy" title="National and depot signals across reserves, flagged activity, and recent disputes." />
              <div className="metric-grid">
                <MetricCard label="Vehicles" value={monitoring.summary.vehicle_count} />
                <MetricCard label="7-Day Transactions" value={monitoring.summary.weekly_transactions} />
                <MetricCard label="7-Day Litres" value={`${Number(monitoring.summary.weekly_litres).toFixed(2)} L`} />
                <MetricCard label="Open Flags" value={monitoring.summary.open_flags} />
              </div>

              <div className="grid two">
                <div className="result-card">
                  <h3>Low Reserve Depots</h3>
                  <SimpleTable
                    headers={["Code", "Depot", "District", "Reserve", "Threshold"]}
                    rows={(monitoring.low_reserve || []).map((item) => [
                      item.code,
                      item.name,
                      item.district,
                      `${Number(item.fuel_reserve_litres).toFixed(2)} L`,
                      `${Number(item.low_reserve_threshold).toFixed(2)} L`,
                    ])}
                    emptyMessage="No depots are currently below the reserve threshold."
                  />
                </div>
                <div className="result-card">
                  <h3>7-Day Consumption by Vehicle Type</h3>
                  <SimpleTable
                    headers={["Vehicle Type", "Litres"]}
                    rows={(monitoring.by_vehicle_type || []).map((item) => [
                      item.name,
                      `${Number(item.litres_dispensed).toFixed(2)} L`,
                    ])}
                    emptyMessage="No vehicle type distribution is available yet."
                  />
                </div>
              </div>

              <div className="grid two">
                <div className="result-card">
                  <h3>Flag Queue</h3>
                  <SimpleTable
                    headers={["Vehicle", "Type", "Severity", "Status", "Action"]}
                    rows={(monitoring.flags || []).map((item) => [
                      item.unique_vehicle_id,
                      item.flag_type,
                      item.severity,
                      item.status,
                      user.role === "super_admin" ? (
                        <button className="ghost-button small" onClick={() => handleBlockVehicle(item.id)}>
                          Block
                        </button>
                      ) : (
                        "Review"
                      ),
                    ])}
                    emptyMessage="No recent flag incidents."
                  />
                </div>
                <div className="result-card">
                  <h3>Recent Disputes</h3>
                  <SimpleTable
                    headers={["Vehicle", "Status", "Created", "Description"]}
                    rows={(monitoring.disputes || []).map((item) => [
                      item.unique_vehicle_id,
                      item.status,
                      new Date(item.created_at).toLocaleString(),
                      item.description,
                    ])}
                    emptyMessage="No disputes have been raised yet."
                  />
                </div>
              </div>
            </section>
          ) : null}
        </main>
      )}
    </div>
  );
}

function SectionHeader({ kicker, title }) {
  return (
    <div className="section-header">
      <p className="eyebrow">{kicker}</p>
      <h2>{title}</h2>
    </div>
  );
}

function Field({ label, value, onChange, type = "text", placeholder, step }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <input
        className="input"
        type={type}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        step={step}
      />
    </label>
  );
}

function SelectField({ label, value, onChange, options }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <select className="input" value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map((option) => (
          <option value={option.value} key={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function MetricCard({ label, value }) {
  return (
    <div className="metric-card">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function SimpleTable({ headers, rows, emptyMessage }) {
  if (!rows || rows.length === 0) {
    return <p className="empty-table">{emptyMessage}</p>;
  }
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {headers.map((header) => (
              <th key={header}>{header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={`${index}-${headers[0]}`}>
              {row.map((cell, cellIndex) => (
                <td key={`${index}-${cellIndex}`}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default App;
