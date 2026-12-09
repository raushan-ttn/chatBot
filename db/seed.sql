-- SHA-256 of the local demo MCP keys documented in the README.
INSERT INTO api_keys (key_hash, team) VALUES
  ('eef94185499ffcff46cce64a13933b3d89f5133e51ffb8571d12f2e4c32e3d64', 'general'),
  ('1f6b4617b713ab6decf5b8290e1370a154c24feca9a2cf80e99929c464a4ad9d', 'hr'),
  ('554880fc3173cb35803024dfe2846a5774b6dd6f7af7e5523324daa3933a8172', 'finance')
ON CONFLICT (key_hash) DO NOTHING;
