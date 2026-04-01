"""Communication layer for sub-agents in the Universal Agent with LangGraph."""

import asyncio
from typing import Dict, Any, List
from dataclasses import dataclass
from enum import Enum


class MessageType(Enum):
    REQUEST = "request"
    RESPONSE = "response"
    NOTIFICATION = "notification"
    ERROR = "error"


@dataclass
class Message:
    """A message between sub-agents."""

    sender: str
    recipient: str
    message_type: MessageType
    content: Dict[str, Any]
    timestamp: float = None
    correlation_id: str = None


class SubAgentCommunicator:
    """Handles communication between sub-agents."""

    def __init__(self):
        self.message_queue: List[Message] = []
        self.agents = {}  # Registry of available agents
        self.pending_requests = {}  # Track ongoing requests

    def register_agent(self, name: str, agent):
        """Register a sub-agent for communication."""
        self.agents[name] = agent

    def send_message(self, message: Message):
        """Send a message to another sub-agent."""
        self.message_queue.append(message)

    async def broadcast_request(
        self, sender: str, content: Dict[str, Any], target_agents: List[str] = None
    ) -> List[Dict[str, Any]]:
        """Broadcast a request to multiple agents and collect responses."""
        responses = []

        # Determine target agents
        if target_agents is None:
            target_agents = [name for name in self.agents.keys() if name != sender]

        # Send request to each target agent
        for agent_name in target_agents:
            message = Message(
                sender=sender,
                recipient=agent_name,
                message_type=MessageType.REQUEST,
                content=content,
            )
            self.send_message(message)

            # Wait for response
            response = await self.wait_for_response(sender, agent_name)
            if response:
                responses.append(response)

        return responses

    async def send_request_and_wait(
        self, sender: str, recipient: str, request: Dict[str, Any], timeout: int = 10
    ) -> Dict[str, Any]:
        """Send a request to another agent and wait for response."""
        from uuid import uuid4

        correlation_id = str(uuid4())

        # Create request message
        req_msg = Message(
            sender=sender,
            recipient=recipient,
            message_type=MessageType.REQUEST,
            content=request,
            correlation_id=correlation_id,
        )

        # Track this request
        self.pending_requests[correlation_id] = None

        # Send the message
        self.send_message(req_msg)

        # Wait for response
        start_time = asyncio.get_event_loop().time()
        while asyncio.get_event_loop().time() - start_time < timeout:
            if (
                correlation_id in self.pending_requests
                and self.pending_requests[correlation_id] is not None
            ):
                response = self.pending_requests[correlation_id]
                del self.pending_requests[correlation_id]
                return response

            await asyncio.sleep(0.1)

        # Timeout occurred
        if correlation_id in self.pending_requests:
            del self.pending_requests[correlation_id]
        return {"error": "Timeout waiting for response", "status": "error"}

    async def wait_for_response(
        self, sender: str, recipient: str, timeout: int = 10
    ) -> Dict[str, Any]:
        """Wait for a response from a specific agent."""
        start_time = asyncio.get_event_loop().time()
        while asyncio.get_event_loop().time() - start_time < timeout:
            # Check message queue for responses directed to sender
            for i, msg in enumerate(self.message_queue):
                if (
                    msg.recipient == sender
                    and msg.sender == recipient
                    and msg.message_type == MessageType.RESPONSE
                ):
                    # Remove and return the message
                    return self.message_queue.pop(i).content

            await asyncio.sleep(0.1)

        return {"error": "Timeout waiting for response", "status": "error"}

    def process_incoming_messages(self):
        """Process all incoming messages in the queue."""
        processed = []
        for msg in self.message_queue[:]:  # Copy to iterate safely
            if msg.recipient in self.agents:
                try:
                    # Deliver message to recipient
                    recipient_agent = self.agents[msg.recipient]
                    result = recipient_agent.receive_message(msg)

                    # Handle responses to pending requests
                    if (
                        msg.correlation_id
                        and msg.correlation_id in self.pending_requests
                    ):
                        self.pending_requests[msg.correlation_id] = result

                    processed.append(msg)
                except Exception as e:
                    print(f"Error delivering message to {msg.recipient}: {e}")

        # Remove processed messages
        for msg in processed:
            if msg in self.message_queue:
                self.message_queue.remove(msg)


communicator = SubAgentCommunicator()
