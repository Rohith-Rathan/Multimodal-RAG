import type { ChatResponse } from "../../api/types";
import AudioResult from "./AudioResult";
import EmptyResults from "./EmptyResults";
import ImageGallery from "./ImageGallery";
import TextResult from "./TextResult";
import VideoResult from "./VideoResult";

export default function ResultList({ response }: { response: ChatResponse }) {
  const { answer, answer_sources = [], answer_error, text_results, media_results, unverified_citations = [], notice } = response;
  const images = media_results.filter((r) => r.modality === "image");
  const audio = media_results.filter((r) => r.modality === "audio");
  const video = media_results.filter((r) => r.modality === "video");
  const nothing = !answer && text_results.length === 0 && media_results.length === 0;

  if (nothing) return <EmptyResults notice={notice} />;
  return (
    <div className="result-list">
      {answer && (
        <section className="answer" aria-label="Answer">
          <p>{answer}</p>
          {answer_sources.length > 0 && (
            <p className="sources">Sources: {answer_sources.map((s) => s.filename).join(", ")}</p>
          )}
          {unverified_citations.map((name) => (
            <p key={name} className="warning" role="alert">
              Warning: the answer cites “{name}”, which was not among the retrieved sources.
            </p>
          ))}
        </section>
      )}
      {answer_error && (
        <p className="note" role="status">The answer could not be generated, but matching content is shown below.</p>
      )}
      {notice && <p className="note" role="status">{notice}</p>}
      {text_results.length > 0 && (
        <section aria-label="Text results">
          <h4>Text</h4>
          {text_results.map((r) => (
            <TextResult key={`${r.file_id}:${r.chunk_index ?? 0}`} result={r} />
          ))}
        </section>
      )}
      {images.length > 0 && (
        <section aria-label="Image results">
          <h4>Images</h4>
          <ImageGallery results={images} />
        </section>
      )}
      {audio.length > 0 && (
        <section aria-label="Audio results">
          <h4>Audio</h4>
          {audio.map((r) => <AudioResult key={r.file_id} result={r} />)}
        </section>
      )}
      {video.length > 0 && (
        <section aria-label="Video results">
          <h4>Video</h4>
          {video.map((r) => <VideoResult key={r.file_id} result={r} />)}
        </section>
      )}
    </div>
  );
}
