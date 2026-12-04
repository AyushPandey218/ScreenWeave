"""Share one loaded OCR engine per process instead of reloading the model on every request."""
import threading

_engines = {}
_lock = threading.Lock()


def get_engine(factory):
    """Return a cached engine built by `factory` (the RapidOCR class, or a test double)."""
    with _lock:
        engine = _engines.get(factory)
        if engine is None:
            engine = factory(intra_op_num_threads=2, inter_op_num_threads=1,
                             max_side_len=960, det_limit_side_len=960, det_limit_type="max")
            _engines[factory] = engine
        return engine
