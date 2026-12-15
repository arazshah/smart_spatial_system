from smart_spatial_system.adaptive.dispatcher import AdaptiveDispatcher


def test_dispatcher_recovers_persisted_queue_without_resubmission():
    class Store:
        def list_runs(self, states=None):
            return [{"run_id": "persisted", "state": "queued"}]

    class Service:
        store = Store()

        def __init__(self):
            self.called = []

        def process_next(self, run_id):
            self.called.append(run_id)

    service = Service()
    AdaptiveDispatcher(service).tick()
    assert service.called == ["persisted"]
