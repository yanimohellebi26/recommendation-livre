function BookCard({ book }) {
  if (!book) return null;

  return (
    <div style={styles.card}>
      {book.cover_url && (
        <img
          src={book.cover_url}
          alt={book.title}
          style={styles.coverImage}
        />
      )}
      <div style={styles.cardContent}>
        <h2 style={styles.title}>{book.title}</h2>
        <p style={styles.author}>{book.author} — {book.year}</p>
        {book.description && (
          <p style={styles.description}>
            {book.description.length > 120
              ? `${book.description.substring(0, 120)}...`
              : book.description}
          </p>
        )}
      </div>
    </div>
  );
}

const styles = {
  card: {
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    backgroundColor: "#ffffff",
    borderRadius: "12px",
    boxShadow: "0 4px 12px rgba(0, 0, 0, 0.1)",
    padding: "15px",
    transition: "transform 0.2s",
    cursor: "pointer",
    overflow: "hidden",
  },
  coverImage: {
    width: "100%",
    height: "200px",
    objectFit: "cover",
    borderRadius: "8px",
    marginBottom: "10px",
  },
  cardContent: {
    textAlign: "center",
  },
  title: {
    fontSize: "1.2rem",
    fontWeight: "bold",
    color: "#333",
    marginBottom: "5px",
  },
  author: {
    fontSize: "1rem",
    fontStyle: "italic",
    color: "#666",
    marginBottom: "10px",
  },
  description: {
    fontSize: "0.9rem",
    color: "#444",
  },
};

export default BookCard;
