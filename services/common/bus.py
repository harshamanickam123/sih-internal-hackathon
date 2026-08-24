"""
NEXUS-Edge message bus wrapper.

Uses real MQTT (paho-mqtt) against a Mosquitto broker so that traffic is
inspectable with any MQTT client (mosquitto_sub, MQTT Explorer, Wireshark).
This is the SAME integration pattern a real AMR fleet uses (VDA 5050 runs
over MQTT/AMQP too) -- nothing here is faked for the demo.

Falls back to an in-process asyncio pub/sub if no broker is reachable, so
the whole stack still runs on a laptop with zero setup during a hackathon
dry-run. Swap BUS_MODE=mqtt when the broker is up for the real demo.
"""
import asyncio
import json
import os
import time

BUS_MODE = os.environ.get("NEXUS_BUS_MODE", "mqtt")  # "mqtt" or "inproc"
MQTT_HOST = os.environ.get("NEXUS_MQTT_HOST", "localhost")
MQTT_PORT = int(os.environ.get("NEXUS_MQTT_PORT", "1883"))

_inproc_subscribers = {}  # topic_prefix -> list[asyncio.Queue]


class Bus:
    """Unified pub/sub interface. Topics mirror real robotics conventions:
       robot/{id}/state, robot/{id}/battery, zone/{id}/token, fleet/tasks, etc.
    """

    def __init__(self, client_id: str):
        self.client_id = client_id
        self._mqtt = None
        self._loop = None

    async def connect(self):
        self._loop = asyncio.get_event_loop()
        if BUS_MODE == "mqtt":
            try:
                import paho.mqtt.client as mqtt
                self._mqtt = mqtt.Client(client_id=self.client_id, clean_session=True)
                self._mqtt.on_message = self._on_mqtt_message
                self._mqtt.connect(MQTT_HOST, MQTT_PORT, keepalive=30)
                self._mqtt.loop_start()
                self._subs = {}
                return
            except Exception as e:
                print(f"[bus:{self.client_id}] MQTT unavailable ({e}); falling back to in-process bus")
        self._mqtt = None  # in-process mode

    def _on_mqtt_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode())
        except Exception:
            payload = msg.payload.decode()
        for pattern, queue in self._subs.items():
            if self._topic_matches(pattern, msg.topic):
                asyncio.run_coroutine_threadsafe(queue.put((msg.topic, payload)), self._loop)

    @staticmethod
    def _topic_matches(pattern: str, topic: str) -> bool:
        p = pattern.split("/")
        t = topic.split("/")
        if len(p) != len(t):
            return False
        return all(pp == "+" or pp == tt for pp, tt in zip(p, t))

    async def publish(self, topic: str, payload: dict):
        payload = {**payload, "_ts": time.time(), "_from": self.client_id}
        data = json.dumps(payload)
        if self._mqtt:
            self._mqtt.publish(topic, data, qos=0)
        else:
            for prefix, subs in _inproc_subscribers.items():
                if self._topic_matches(prefix, topic):
                    for q in subs:
                        await q.put((topic, payload))

    async def subscribe(self, topic_pattern: str) -> asyncio.Queue:
        q = asyncio.Queue()
        if self._mqtt:
            self._subs[topic_pattern] = q
            self._mqtt.subscribe(topic_pattern.replace("+", "+"))
        else:
            _inproc_subscribers.setdefault(topic_pattern, []).append(q)
        return q
