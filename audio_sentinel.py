try:
    import pyaudio
except ImportError:
    pyaudio = None
import numpy as np
import threading
import time

class AudioSentinel:
    def __init__(self, rate=44100, chunk=1024, scream_freq_min=2000, scream_freq_max=4000, threshold=5000, logger=None):
        self.rate = rate
        self.chunk = chunk
        self.scream_freq_min = scream_freq_min
        self.scream_freq_max = scream_freq_max
        self.threshold = threshold
        self.logger = logger
        self.panic_level = 0.0
        self.running = False
        self.lock = threading.Lock()
        self.thread = None

    def start(self):
        if self.running:
            return
        if pyaudio is None:
            print("PyAudio not available. Audio panic detection disabled.")
            return
        self.running = True
        self.thread = threading.Thread(target=self._listen, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()

    def _listen(self):
        if pyaudio is None:
            return
        p = pyaudio.PyAudio()
        try:
            stream = p.open(format=pyaudio.paInt16,
                            channels=1,
                            rate=self.rate,
                            input=True,
                            frames_per_buffer=self.chunk)
        except Exception as e:
            print(f"Audio Error: {e}")
            self.running = False
            return

        while self.running:
            try:
                data = np.frombuffer(stream.read(self.chunk, exception_on_overflow=False), dtype=np.int16)
                fft_data = np.fft.fft(data)
                freqs = np.fft.fftfreq(len(fft_data), 1.0/self.rate)
                
                # Magnitude spectrum
                mag = np.abs(fft_data)
                
                # Filter for scream frequencies
                idx = np.where((freqs >= self.scream_freq_min) & (freqs <= self.scream_freq_max))
                if len(idx[0]) > 0:
                    energy = np.sum(mag[idx])
                    
                    # Normalize panic level (0.0 to 1.0) based on threshold
                    current_panic = min(energy / self.threshold, 1.0)
                    
                    with self.lock:
                        # Decay old panic level, take max of new
                        self.panic_level = max(current_panic, self.panic_level * 0.9)
                        
                        if self.panic_level > 0.8 and self.logger:
                             self.logger.log_warning("AUDIO_SENTINEL", f"High frequency scream detected (Level: {self.panic_level:.2f})")
                
                time.sleep(0.01)
                
            except Exception as e:
                print(f"Audio Loop Error: {e}")
                break

        stream.stop_stream()
        stream.close()
        p.terminate()

    def get_panic_level(self):
        with self.lock:
            return self.panic_level
