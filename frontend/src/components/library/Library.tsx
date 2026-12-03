import { MODALITIES } from "../../limits";
import { useLibrary } from "../../state/LibraryContext";
import ModalityGroup from "./ModalityGroup";

export default function Library() {
  const { groups, loading, error, refresh } = useLibrary();
  const total = MODALITIES.reduce((n, m) => n + (groups[m]?.length ?? 0), 0);
  const firstLoad = loading && total === 0 && !error;

  if (error && total === 0) {
    return (
      <div className="library-error" role="alert">
        <p>{error}</p>
        <button type="button" onClick={() => void refresh()}>Retry</button>
      </div>
    );
  }
  if (firstLoad) {
    return (
      <div className="skeleton" aria-busy="true" aria-label="Loading library">
        {MODALITIES.map((m) => (
          <div key={m} className="skeleton-row" />
        ))}
      </div>
    );
  }
  return (
    <div className="library">
      {total === 0 && <p className="hint">Your library is empty. Upload a file to get started.</p>}
      {error && (
        <p role="alert" className="library-error">
          {error} <button type="button" onClick={() => void refresh()}>Retry</button>
        </p>
      )}
      {MODALITIES.map((m) => (
        <ModalityGroup key={m} modality={m} files={groups[m] ?? []} />
      ))}
    </div>
  );
}
