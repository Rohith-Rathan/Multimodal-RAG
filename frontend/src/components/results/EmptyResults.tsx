export default function EmptyResults({ notice }: { notice?: string | null }) {
  return <p className="empty-results">{notice || "No relevant content found."}</p>;
}
