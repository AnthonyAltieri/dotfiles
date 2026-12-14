// Keep screen and frame IDs stable across design rounds.
const board = {
  id: "forma-player",
  title: "Forma",
  replies: {}, // Keyed by comment ID. Store { status: "addressed" | "question", text }.
  screens: [
    {
      id: "player", title: "Now playing", width: 390, height: 844,
      frames: [
        { id: "a", title: "Classic", src: "player.html#a" },
        { id: "b", title: "Immersive", src: "player.html#b" },
        { id: "c", title: "Vinyl", src: "player.html#c" },
        { id: "d", title: "Queue", src: "player.html#d" },
        { id: "e", title: "Studio", src: "player.html#e" },
        { id: "chosen", title: "Chosen", src: "player.html#chosen", chosen: true }
      ]
    }
  ]
};
