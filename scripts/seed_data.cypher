// CinemaTick sample database seed script
// Run this in Neo4j Browser after starting Docker Compose.

MATCH (n) DETACH DELETE n;

CREATE CONSTRAINT user_email_unique IF NOT EXISTS FOR (u:User) REQUIRE u.email IS UNIQUE;
CREATE CONSTRAINT event_name_unique IF NOT EXISTS FOR (e:Event) REQUIRE e.name IS UNIQUE;
CREATE CONSTRAINT venue_name_unique IF NOT EXISTS FOR (v:Venue) REQUIRE v.name IS UNIQUE;
CREATE CONSTRAINT category_name_unique IF NOT EXISTS FOR (c:Category) REQUIRE c.name IS UNIQUE;

CREATE (admin:User {
  name: 'CinemaTick Admin',
  email: 'admin@cinematick.com',
  phone: '0000000000',
  password_hash: 'pbkdf2_sha256$120000$8Oie3WkqJE9+E+wtUA3ltQ==$chRRPpRJ1HMSZh8BvOMVN4XcEVs2Ng9dmHg1Io2Bs+E=',
  is_admin: true,
  created_at: toString(datetime())
});

CREATE (user:User {
  name: 'Demo User',
  email: 'user@cinematick.com',
  phone: '1111111111',
  password_hash: 'pbkdf2_sha256$120000$cgbt5GBwIcxTaNSnc9i2uw==$Vyo7JAqtlHo6cuwAHleRkVxbaQ5ub8kncNQfzDl5YWs=',
  is_admin: false,
  created_at: toString(datetime())
});

MERGE (movie:Category {name: 'Movie'});
MERGE (concert:Category {name: 'Concert'});
MERGE (theatre:Category {name: 'Theatre'});
MERGE (sports:Category {name: 'Sports'});

MERGE (v1:Venue {name: 'Downtown Cinema Hall'});
MERGE (v2:Venue {name: 'City Music Arena'});
MERGE (v3:Venue {name: 'Grand Theatre'});
MERGE (v4:Venue {name: 'Harbor Stadium'});

CREATE (e1:Event {
  name: 'Inception Re-Release',
  date: '2026-07-12',
  time: '19:00',
  total_seats: 60,
  vip_price: 25.00,
  standard_price: 14.00,
  description: 'A special screening of the sci-fi classic with reserved seating.',
  created_at: toString(datetime())
})-[:HELD_AT]->(v1);
CREATE (e1)-[:BELONGS_TO]->(movie);

CREATE (e2:Event {
  name: 'Summer Beats Live',
  date: '2026-07-18',
  time: '20:30',
  total_seats: 60,
  vip_price: 55.00,
  standard_price: 30.00,
  description: 'Outdoor concert night with VIP and standard sections.',
  created_at: toString(datetime())
})-[:HELD_AT]->(v2);
CREATE (e2)-[:BELONGS_TO]->(concert);

CREATE (e3:Event {
  name: 'Hamlet Night Show',
  date: '2026-07-22',
  time: '18:30',
  total_seats: 60,
  vip_price: 40.00,
  standard_price: 22.00,
  description: 'Classic theatre performance with front-row VIP pricing.',
  created_at: toString(datetime())
})-[:HELD_AT]->(v3);
CREATE (e3)-[:BELONGS_TO]->(theatre);

CREATE (e4:Event {
  name: 'UMassD Alumni Match',
  date: '2026-08-02',
  time: '16:00',
  total_seats: 60,
  vip_price: 35.00,
  standard_price: 18.00,
  description: 'Community sports event with reserved seats.',
  created_at: toString(datetime())
})-[:HELD_AT]->(v4);
CREATE (e4)-[:BELONGS_TO]->(sports);

MATCH (u:User {email: 'user@cinematick.com'}), (e:Event {name: 'Inception Re-Release'})
CREATE (u)-[:BOOKED {
  booking_id: 'DEMO1234',
  seats: ['A1', 'A2', 'C1'],
  seat_info: '[{"seat":"A1","type":"VIP"},{"seat":"A2","type":"VIP"},{"seat":"C1","type":"Standard"}]',
  total_price: 64.00,
  status: 'CONFIRMED',
  booked_at: toString(datetime())
}]->(e);
