INSERT INTO companies (name, registration_no)
VALUES
  ('Bhutan National Fuel Corporation', 'BNFC-001'),
  ('Druk Fuel Logistics', 'DFL-002')
ON CONFLICT (registration_no) DO NOTHING;

WITH company_one AS (
  SELECT id FROM companies WHERE registration_no = 'BNFC-001'
),
company_two AS (
  SELECT id FROM companies WHERE registration_no = 'DFL-002'
)
INSERT INTO depots (company_id, code, name, district, address, gps_lat, gps_lng, fuel_reserve_litres, low_reserve_threshold)
SELECT id, 'THI-01', 'Thimphu Main Depot', 'Thimphu', 'Changzamtog Industrial Area', 27.4728, 89.6390, 50000, 12000 FROM company_one
ON CONFLICT (code) DO NOTHING;

WITH company_one AS (
  SELECT id FROM companies WHERE registration_no = 'BNFC-001'
)
INSERT INTO depots (company_id, code, name, district, address, gps_lat, gps_lng, fuel_reserve_litres, low_reserve_threshold)
SELECT id, 'PAR-02', 'Paro Valley Depot', 'Paro', 'Paro town service corridor', 27.4305, 89.4133, 26000, 8000 FROM company_one
ON CONFLICT (code) DO NOTHING;

WITH company_two AS (
  SELECT id FROM companies WHERE registration_no = 'DFL-002'
)
INSERT INTO depots (company_id, code, name, district, address, gps_lat, gps_lng, fuel_reserve_litres, low_reserve_threshold)
SELECT id, 'PUN-03', 'Punakha River Depot', 'Punakha', 'Punakha service road', 27.5910, 89.8770, 18000, 6000 FROM company_two
ON CONFLICT (code) DO NOTHING;

INSERT INTO vehicle_types (name, identifier, fuel_type, quota_litres, is_active)
VALUES
  ('Motorcycle / Scooter', 'TW', 'Petrol', 5, TRUE),
  ('Motor Car', 'MC', 'Petrol/Diesel', 15, TRUE),
  ('Van', 'VA', 'Diesel', 40, TRUE),
  ('Bus (Private)', 'BP', 'Diesel', 60, TRUE),
  ('Bus (Public/SLTB)', 'BS', 'Diesel', 80, TRUE),
  ('Motor Lorry', 'ML', 'Diesel', 200, TRUE),
  ('Light Motor Lorry', 'LM', 'Diesel', 100, TRUE),
  ('Prime Mover', 'PM', 'Diesel', 250, TRUE),
  ('Ambulance', 'AM', 'Diesel/Petrol', 9999, TRUE),
  ('Special Purpose Vehicle', 'SP', 'Diesel', 40, TRUE),
  ('Agricultural Vehicle', 'AV', 'Diesel', 50, TRUE),
  ('Quadricycle', 'QU', 'Petrol', 5, TRUE)
ON CONFLICT (name) DO NOTHING;
