export type RecorderStatus = 'idle' | 'recording' | 'ready' | 'denied' | 'unsupported' | 'error';

const MIME_CANDIDATES = ['audio/mp4', 'audio/aac', 'audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/ogg'];

export function pickRecorderMime(
  isTypeSupported: ((type: string) => boolean) | undefined = typeof MediaRecorder !== 'undefined'
    ? MediaRecorder.isTypeSupported?.bind(MediaRecorder)
    : undefined,
): string | undefined {
  if (!isTypeSupported) return undefined;
  return MIME_CANDIDATES.find((type) => {
    try {
      return isTypeSupported(type);
    } catch {
      return false;
    }
  });
}

export function canRecord(): boolean {
  return typeof navigator !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia) && typeof MediaRecorder !== 'undefined';
}

export class CardRecorder {
  status: RecorderStatus = canRecord() ? 'idle' : 'unsupported';
  message = this.status === 'unsupported' ? 'This browser cannot record audio.' : '';
  private recorder: MediaRecorder | null = null;
  private stream: MediaStream | null = null;
  private chunks: Blob[] = [];
  private objectUrl: string | null = null;
  private player: HTMLAudioElement | null = null;
  cardId: string | null = null;

  get playbackUrl(): string | null {
    return this.objectUrl;
  }

  async start(cardId: string): Promise<void> {
    this.stopPlayback();
    if (!canRecord()) {
      this.status = 'unsupported';
      this.message = 'This browser cannot record audio.';
      return;
    }
    this.releaseClip();
    this.cardId = cardId;
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (error) {
      const name = error instanceof DOMException ? error.name : '';
      this.status = name === 'NotAllowedError' || name === 'PermissionDeniedError' ? 'denied' : 'error';
      this.message =
        this.status === 'denied'
          ? 'Microphone permission was denied. Allow the mic in the browser settings to record.'
          : 'The microphone could not be opened.';
      this.stopTracks();
      return;
    }
    const mimeType = pickRecorderMime();
    try {
      this.recorder = mimeType ? new MediaRecorder(this.stream, { mimeType }) : new MediaRecorder(this.stream);
    } catch {
      this.recorder = new MediaRecorder(this.stream);
    }
    this.chunks = [];
    this.recorder.addEventListener('dataavailable', (event) => {
      if (event.data.size > 0) this.chunks.push(event.data);
    });
    this.recorder.addEventListener('stop', () => {
      const type = this.recorder?.mimeType || mimeType || 'audio/mp4';
      const blob = new Blob(this.chunks, { type });
      this.releaseClip();
      if (blob.size > 0) {
        this.objectUrl = URL.createObjectURL(blob);
        this.status = 'ready';
        this.message = '';
      } else {
        this.status = 'error';
        this.message = 'The recording was empty. Try again.';
      }
      this.stopTracks();
    });
    this.recorder.start();
    this.status = 'recording';
    this.message = 'Recording… tap Stop when you finish.';
  }

  stop(): void {
    if (this.recorder && this.recorder.state !== 'inactive') {
      this.recorder.stop();
      return;
    }
    this.stopTracks();
  }

  async play(): Promise<void> {
    if (!this.objectUrl) return;
    this.stopPlayback();
    this.player = new Audio(this.objectUrl);
    this.player.setAttribute('playsinline', 'true');
    await this.player.play();
  }

  resetForCard(cardId: string | null): void {
    if (this.cardId === cardId && this.status !== 'recording') return;
    this.stop();
    this.stopPlayback();
    this.releaseClip();
    this.cardId = cardId;
    this.status = canRecord() ? 'idle' : 'unsupported';
    this.message = this.status === 'unsupported' ? 'This browser cannot record audio.' : '';
  }

  dispose(): void {
    this.resetForCard(null);
  }

  private stopPlayback(): void {
    if (!this.player) return;
    this.player.pause();
    this.player.src = '';
    this.player = null;
  }

  private releaseClip(): void {
    if (this.objectUrl) {
      URL.revokeObjectURL(this.objectUrl);
      this.objectUrl = null;
    }
  }

  private stopTracks(): void {
    this.stream?.getTracks().forEach((track) => track.stop());
    this.stream = null;
    this.recorder = null;
  }
}
