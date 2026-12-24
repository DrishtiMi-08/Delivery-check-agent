"""Keeps data in memory. Replace with a database class that has the same methods."""
import hashlib, uuid

def _hash(phone):
    return hashlib.sha256(phone.encode()).hexdigest()   # avoid keeping raw numbers

class MemoryStore:
    def __init__(self):
        self.conversations, self.opted_out = {}, set()

    def add(self, conversation):
        conversation_id = uuid.uuid4().hex
        self.conversations[conversation_id] = conversation
        return conversation_id

    def get(self, conversation_id):
        return self.conversations.get(conversation_id)

    def opt_out(self, phone):
        self.opted_out.add(_hash(phone))

    def is_opted_out(self, phone):
        return _hash(phone) in self.opted_out