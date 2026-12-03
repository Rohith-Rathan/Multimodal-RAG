import { MODALITIES } from "../../limits";
import { useLibrary } from "../../state/LibraryContext";
import { useUploadQueue } from "../../state/useUploadQueue";
import Library from "../library/Library";
import UploadQueue from "../upload/UploadQueue";
import UploadZone from "../upload/UploadZone";

export default function Sidebar() {
  const { groups, refresh } = useLibrary();
  const counts = Object.fromEntries(MODALITIES.map((m) => [m, groups[m]?.length ?? 0]));
  const { items, add, retry, clearFinished } = useUploadQueue(counts, refresh);
  return (
    <>
      <UploadZone onFiles={add} />
      <UploadQueue items={items} onRetry={retry} onClear={clearFinished} />
      <Library />
    </>
  );
}
