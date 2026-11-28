export default function NoteCard({ title, children }) {
  return (
    <aside className="note-card">
      <strong className="note-card__title">{title}</strong>
      <div className="note-card__body">{children}</div>
    </aside>
  );
}
