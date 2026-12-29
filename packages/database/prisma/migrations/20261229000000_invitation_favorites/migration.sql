BEGIN;
CREATE TABLE "invitation_favorites" (
  "user_id" UUID NOT NULL REFERENCES "users"("id") ON DELETE CASCADE ON UPDATE CASCADE,
  "template_id" VARCHAR(80) NOT NULL,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY ("user_id", "template_id")
);
ALTER TABLE "invitation_favorites" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "invitation_favorites" FORCE ROW LEVEL SECURITY;
CREATE POLICY "own_invitation_favorites" ON "invitation_favorites"
  USING (user_id = nullif(current_setting('app.current_user_id', true), '')::uuid)
  WITH CHECK (user_id = nullif(current_setting('app.current_user_id', true), '')::uuid);
REVOKE ALL ON "invitation_favorites" FROM PUBLIC, weddingos_app, weddingos_worker;
GRANT SELECT, INSERT, DELETE ON "invitation_favorites" TO weddingos_app;
COMMIT;
