from broker.base_broker import BaseBroker
from broker.mock_broker import MockBroker
from broker.zerodha import zerodha_broker


def get_broker(use_mock: bool = True) -> BaseBroker:
    if use_mock:
        return MockBroker()
    return zerodha_broker
