function BookCard({ book }) {
  if (!book) return null;

  return (
    <div style={{
      marginTop: "1.5rem",
      padding: "1rem",
      border: "1px solid #ddd",
      borderRadius: "12px",
      backgroundColor: "#f9f9f9",
      boxShadow: "0 4px 12px rgba(0,0,0,0.1)",
      display: "flex",
      gap: "1rem",
      alignItems: "flex-start",
      transition: "transform 0.2s, box-shadow 0.2s",
      cursor: "pointer",
    }}
    onMouseEnter={(e) => {
      e.currentTarget.style.transform = "scale(1.02)";
      e.currentTarget.style.boxShadow = "0 6px 16px rgba(0,0,0,0.15)";
    }}
    onMouseLeave={(e) => {
      e.currentTarget.style.transform = "scale(1)";
      e.currentTarget.style.boxShadow = "0 4px 12px rgba(0,0,0,0.1)";
    }}
    >
      {book.cover_url && (
        <img
          src={book.cover_url}
          alt={book.title}
          style={{
            width: "120px",
            height: "180px",
            borderRadius: "8px",
            objectFit: "cover",
            flexShrink: 0,
          }}
        />
      )}

      <div>
        <h2 style={{
          margin: 0,
          fontSize: "1.5rem",
          color: "#333",
        }}>{book.title}</h2>

        <p style={{
          margin: "4px 0",
          fontStyle: "italic",
          color: "#666",
        }}>
          {book.author} — {book.year}
        </p>

        {book.description && (
          <p style={{
            marginTop: "0.75rem",
            lineHeight: 1.6,
            color: "#444",
          }}>
            {book.description}
          </p>
        )}
      </div>
    </div>
  );
}

export default BookCard;
