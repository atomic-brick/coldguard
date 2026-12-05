// ColdGuard graph schema: uniqueness constraints and indexes.
// Node and relationship meanings: docs/SCOPE.md §0 and §3.

// --- Fleet and equipment ---
CREATE CONSTRAINT store_id IF NOT EXISTS FOR (n:Store) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT rack_id IF NOT EXISTS FOR (n:Rack) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT unit_id IF NOT EXISTS FOR (n:Unit) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT controller_id IF NOT EXISTS FOR (n:Controller) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT model_name IF NOT EXISTS FOR (n:ControllerModel) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT sensor_id IF NOT EXISTS FOR (n:Sensor) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT netnode_id IF NOT EXISTS FOR (n:NetNode) REQUIRE n.id IS UNIQUE;

// --- Contents and requirements ---
CREATE CONSTRAINT batch_id IF NOT EXISTS FOR (n:Batch) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT product_name IF NOT EXISTS FOR (n:Product) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT category_name IF NOT EXISTS FOR (n:Category) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT requirement_id IF NOT EXISTS FOR (n:Requirement) REQUIRE n.id IS UNIQUE;

// --- Policy (changing any of this is itself a guarded change: C11) ---
CREATE CONSTRAINT operation_name IF NOT EXISTS FOR (n:Operation) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT state_name IF NOT EXISTS FOR (n:State) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT window_id IF NOT EXISTS FOR (n:Window) REQUIRE n.id IS UNIQUE;

// --- People, vendors, updates ---
CREATE CONSTRAINT person_id IF NOT EXISTS FOR (n:Person) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT agent_id IF NOT EXISTS FOR (n:Agent) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT approval_id IF NOT EXISTS FOR (n:Approval) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT role_name IF NOT EXISTS FOR (n:Role) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT vendor_name IF NOT EXISTS FOR (n:Vendor) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT key_id IF NOT EXISTS FOR (n:Key) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT update_id IF NOT EXISTS FOR (n:Update) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT version_id IF NOT EXISTS FOR (n:Version) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT guard_id IF NOT EXISTS FOR (n:GuardInstance) REQUIRE n.id IS UNIQUE;

// --- Events and evidence ---
CREATE CONSTRAINT change_id IF NOT EXISTS FOR (n:Change) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT incident_id IF NOT EXISTS FOR (n:Incident) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT evaluation_id IF NOT EXISTS FOR (n:Evaluation) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT checkpoint_seq IF NOT EXISTS FOR (n:Checkpoint) REQUIRE n.seq IS UNIQUE;
