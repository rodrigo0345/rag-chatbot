#!/bin/bash

# Wait for MongoDB to start up
until mongosh --host mongo --eval "db.adminCommand('ping')"; do
  echo "Waiting for MongoDB to start..."
  sleep 2
done

echo "MongoDB started. Initializing replica set..."

# Initiate the replica set.
# The use of 'rs.initiate' with a configuration object is idempotent, so running multiple times has no effect
mongosh --host mongo <<EOF
rs.initiate({
  _id: "rs0",
  members: [
    { _id: 0, host: "mongo:27017" }
  ]
})
EOF

echo "Replica set initialized."
