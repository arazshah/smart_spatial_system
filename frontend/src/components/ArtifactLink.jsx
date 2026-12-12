import { useState } from 'react';
import { downloadArtifact } from '../api/client';

export default function ArtifactLink({path, children, className = 'download-link', ...props}) {
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  async function download() {
    setBusy(true); setError('');
    try { await downloadArtifact(path); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  return <>
    <button {...props} type="button" className={className} disabled={busy} onClick={download}>
      {busy ? 'Downloading…' : children}
    </button>
    {error && <span role="alert" className="alert error">{error}</span>}
  </>;
}
