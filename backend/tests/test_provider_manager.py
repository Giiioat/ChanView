from app.data.providers.manager import ProviderManager

class Provider:
    def __init__(self, name):
        self.name = name

def test_provider_failure_cooldown_and_success_reset():
    now = [100.0]
    primary, backup = Provider("primary"), Provider("backup")
    manager = ProviderManager([primary, backup], cooldown_seconds=30, clock=lambda: now[0])
    assert manager.available() == [primary, backup]
    manager.mark_failure(primary, TimeoutError("offline"))
    assert manager.available() == [backup]
    now[0] += 31
    assert manager.available() == [primary, backup]
    manager.mark_failure(primary, TimeoutError("offline"))
    manager.mark_success(primary)
    assert manager.status()["primary"]["failures"] == 0
