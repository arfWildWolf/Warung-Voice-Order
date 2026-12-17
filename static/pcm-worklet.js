class PcmCaptureProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();
    const processorOptions = (options && options.processorOptions) || {};
    this.targetSampleRate = processorOptions.targetSampleRate || 16000;
    this.ratio = sampleRate / this.targetSampleRate;
    this.residual = new Float32Array(0);
    this.phase = 0;
    this.port.onmessage = (event) => {
      if (event.data && event.data.type === "flush") {
        this.residual = new Float32Array(0);
        this.phase = 0;
        this.port.postMessage({ type: "flushed" });
      }
    };
  }

  downsample(input) {
    if (Math.abs(this.ratio - 1) < 1e-6) {
      return input.slice(0);
    }
    const combined = new Float32Array(this.residual.length + input.length);
    combined.set(this.residual, 0);
    combined.set(input, this.residual.length);

    const available = combined.length - this.phase;
    const outLength = Math.floor(available / this.ratio);
    if (outLength <= 0) {
      this.residual = combined;
      return null;
    }

    const output = new Float32Array(outLength);
    let pos = this.phase;
    for (let i = 0; i < outLength; i++) {
      const end = pos + this.ratio;
      const startIndex = Math.floor(pos);
      const endIndex = Math.floor(end);
      let acc = 0;

      if (startIndex === endIndex) {
        acc = combined[startIndex] * this.ratio;
      } else {
        const firstWeight = startIndex + 1 - pos;
        acc += combined[startIndex] * firstWeight;
        for (let j = startIndex + 1; j < endIndex; j++) {
          acc += combined[j];
        }
        const lastWeight = end - endIndex;
        if (lastWeight > 0 && endIndex < combined.length) {
          acc += combined[endIndex] * lastWeight;
        }
      }
      output[i] = acc / this.ratio;
      pos = end;
    }

    const consumed = Math.floor(pos);
    this.phase = pos - consumed;
    this.residual = combined.slice(consumed);
    return output;
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0];
    if (!channel || channel.length === 0) return true;
    const samples = this.downsample(channel);
    if (samples && samples.length > 0) {
      let sumSquares = 0;
      for (let i = 0; i < samples.length; i++) {
        sumSquares += samples[i] * samples[i];
      }
      const rms = Math.sqrt(sumSquares / samples.length);
      this.port.postMessage({ type: "samples", samples, rms }, [samples.buffer]);
    }
    return true;
  }
}

registerProcessor("pcm-capture", PcmCaptureProcessor);
