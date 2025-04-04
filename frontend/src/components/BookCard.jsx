function BookCard({ book }) {
    if (!book) return null;
  
    return (
      <div style={{
        marginTop: "1.5rem",
        padding: "1rem",
        border: "1px solid #ccc",
        borderRadius: "10px",
        backgroundColor: "#ffffff",
        boxShadow: "0 4px 12px rgba(0,0,0,0.05)",
        display: "flex",
        gap: "1rem",
        alignItems: "flex-start"
      }}>
        {book.cover_url && (
          <img
            src={book.cover_url}
            alt={book.title}
            style={{
              width: "140px",
              height: "auto",
              borderRadius: "8px",
              objectFit: "cover",
              flexShrink: 0
            }}
          />
        )}
  
        <div>
          <h2 style={{
            margin: 0,
            fontSize: "1.3rem",
            color: "#333"
          }}>{book.title}</h2>
  
          <p style={{
            margin: "4px 0",
            fontStyle: "italic",
            color: "#666"
          }}>
            {book.author} — {book.year}
          </p>
  
          {book.description && (
            <p style={{
              marginTop: "0.75rem",
              lineHeight: 1.5,
              color: "#444"
            }}>
              {book.description}
            </p>
          )}
        </div>
      </div>
    );
  }
  
  export default BookCard;
  