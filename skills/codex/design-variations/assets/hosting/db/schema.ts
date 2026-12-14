import { integer, sqliteTable, text } from "drizzle-orm/sqlite-core";
import { sql } from "drizzle-orm";

export const comments = sqliteTable("comments", {
  id: text("id").primaryKey(),
  screen: text("screen").notNull(),
  frame: text("frame").notNull(),
  target: text("target").notNull(),
  x: integer("x").notNull(),
  y: integer("y").notNull(),
  w: integer("w").notNull(),
  h: integer("h").notNull(),
  message: text("message").notNull(),
  created: text("created").default(sql`CURRENT_TIMESTAMP`).notNull(),
});
