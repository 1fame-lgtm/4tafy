import AVFoundation
import Flutter
import MediaPlayer
import UIKit
import UserNotifications

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    // notifications (nouvelles sorties) visibles même quand l'app est ouverte
    UNUserNotificationCenter.current().delegate = self
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    if let registrar = engineBridge.pluginRegistry.registrar(forPlugin: "FourtafyAudioPlugin") {
      FourtafyAudioPlugin.register(with: registrar)
    }
  }
}

// MARK: - Moteur audio de 4tafy (AVAudioEngine)
//
// lecteur → mixeur (volume, panoramique : AVANT les effets) → vitesse vinyle → tempo / hauteur → égaliseur
// (6 bandes + basses de la sono et air pour le mode scène) → écho → réverbe → limiteur → sortie.
// Écran verrouillé et Centre de contrôle (MPNowPlayingInfoCenter), touches du casque (MPRemoteCommandCenter),
// appels (interruption), casque débranché (pause), changement de sortie (le moteur repart).
final class FourtafyAudioPlugin: NSObject, FlutterPlugin, FlutterStreamHandler {
  static var shared: FourtafyAudioPlugin?

  private let engine = AVAudioEngine()
  private let player = AVAudioPlayerNode()
  private let pre = AVAudioMixerNode()
  private let varispeed = AVAudioUnitVarispeed()
  private let timePitch = AVAudioUnitTimePitch()
  private let eq = AVAudioUnitEQ(numberOfBands: 8)
  private let delay = AVAudioUnitDelay()
  private let reverb = AVAudioUnitReverb()
  private let limiter = AVAudioUnitEffect(audioComponentDescription: AudioComponentDescription(
    componentType: kAudioUnitType_Effect, componentSubType: kAudioUnitSubType_PeakLimiter,
    componentManufacturer: kAudioUnitManufacturer_Apple, componentFlags: 0, componentFlagsMask: 0))

  private var file: AVAudioFile?
  private var fileRate: Double = 44100
  private var startFrame: AVAudioFramePosition = 0
  private var pausedAt: Double = 0
  private var token = 0
  private var playing = false
  private var sink: FlutterEventSink?
  private var ticker: Timer?
  private var volume: Float = 1
  private var basePan: Float = 0
  private var eightD = false
  private var eightDPeriod: Double = 8
  private var eightDStart = Date()
  private var nowInfo: [String: Any] = [:]
  private var wired = false

  static func register(with registrar: FlutterPluginRegistrar) {
    let inst = FourtafyAudioPlugin()
    shared = inst
    let ch = FlutterMethodChannel(name: "fourtafy/audio", binaryMessenger: registrar.messenger())
    registrar.addMethodCallDelegate(inst, channel: ch)
    let ev = FlutterEventChannel(name: "fourtafy/audio/events", binaryMessenger: registrar.messenger())
    ev.setStreamHandler(inst)
    inst.setup()
  }

  // MARK: événements vers Dart
  func onListen(withArguments arguments: Any?, eventSink events: @escaping FlutterEventSink) -> FlutterError? {
    sink = events
    return nil
  }

  func onCancel(withArguments arguments: Any?) -> FlutterError? {
    sink = nil
    return nil
  }

  private func send(_ e: [String: Any]) {
    DispatchQueue.main.async { self.sink?(e) }
  }

  // MARK: mise en place
  private func setup() {
    let s = AVAudioSession.sharedInstance()
    try? s.setCategory(.playback, mode: .default, options: [])
    try? s.setActive(true)
    engine.attach(player)
    engine.attach(pre)
    engine.attach(varispeed)
    engine.attach(timePitch)
    engine.attach(eq)
    engine.attach(delay)
    engine.attach(reverb)
    engine.attach(limiter)
    configureEQ(gains: [0, 0, 0, 0, 0, 0], preamp: 0, stageBass: 0, stageAir: 0, on: false)
    varispeed.bypass = true
    timePitch.bypass = true
    delay.bypass = true
    delay.wetDryMix = 0
    reverb.bypass = true
    reverb.wetDryMix = 0

    let nc = NotificationCenter.default
    nc.addObserver(self, selector: #selector(onInterruption(_:)), name: AVAudioSession.interruptionNotification, object: s)
    nc.addObserver(self, selector: #selector(onRouteChange(_:)), name: AVAudioSession.routeChangeNotification, object: s)
    nc.addObserver(self, selector: #selector(onConfigChange(_:)), name: .AVAudioEngineConfigurationChange, object: engine)
    nc.addObserver(self, selector: #selector(onReset(_:)), name: AVAudioSession.mediaServicesWereResetNotification, object: s)
    setupRemote()
    ticker = Timer.scheduledTimer(withTimeInterval: 0.2, repeats: true) { [weak self] _ in self?.tick() }
  }

  /// Branche la chaîne pour le format du fichier (le mixeur d'entrée convertit vers le format de la sortie).
  private func wire(for fmt: AVAudioFormat) {
    if engine.isRunning { engine.stop() }
    if wired {
      for node in [player, pre, varispeed, timePitch, eq, delay, reverb, limiter] as [AVAudioNode] {
        engine.disconnectNodeOutput(node)
      }
    }
    let outRate = engine.outputNode.outputFormat(forBus: 0).sampleRate
    let stereo = AVAudioFormat(standardFormatWithSampleRate: outRate > 0 ? outRate : fmt.sampleRate, channels: 2)
    engine.connect(player, to: pre, format: fmt)
    engine.connect(pre, to: varispeed, format: stereo)
    engine.connect(varispeed, to: timePitch, format: stereo)
    engine.connect(timePitch, to: eq, format: stereo)
    engine.connect(eq, to: delay, format: stereo)
    engine.connect(delay, to: reverb, format: stereo)
    engine.connect(reverb, to: limiter, format: stereo)
    engine.connect(limiter, to: engine.mainMixerNode, format: stereo)
    wired = true
    player.volume = volume
    player.pan = basePan
    engine.prepare()
  }

  private func startEngine() {
    if !engine.isRunning {
      do { try engine.start() } catch { send(["type": "error", "msg": "\(error.localizedDescription)"]) }
    }
  }

  /// Lance le lecteur seulement si le moteur tourne (sinon iOS ferme l'app). Renvoie true si ça joue.
  @discardableResult
  private func playNode() -> Bool {
    startEngine()
    guard engine.isRunning else { return false }
    player.play()
    return true
  }

  // MARK: commandes depuis Dart
  func handle(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
    let a = call.arguments as? [String: Any] ?? [:]
    switch call.method {
    case "open":
      open(path: a["path"] as? String ?? "", start: a["start"] as? Double ?? 0, autoplay: a["autoplay"] as? Bool ?? true,
           result: result)
    case "play":
      play(); result(nil)
    case "pause":
      pause(); result(nil)
    case "stop":
      stop(); result(nil)
    case "seek":
      seek(to: a["pos"] as? Double ?? 0); result(nil)
    case "volume":
      volume = Float(a["v"] as? Double ?? 1)
      player.volume = volume
      result(nil)
    case "effects":
      applyEffects(a); result(nil)
    case "nowPlaying":
      setNowPlaying(a); result(nil)
    case "keepAwake":   // l'écran ne se verrouille pas pendant l'envoi d'une playlist
      UIApplication.shared.isIdleTimerDisabled = a["on"] as? Bool ?? false
      result(nil)
    case "position":
      result(position())
    default:
      result(FlutterMethodNotImplemented)
    }
  }

  private func open(path: String, start: Double, autoplay: Bool, result: @escaping FlutterResult) {
    token += 1
    player.stop()
    do {
      let f = try AVAudioFile(forReading: URL(fileURLWithPath: path))
      file = f
      fileRate = f.processingFormat.sampleRate
      wire(for: f.processingFormat)
      startEngine()
      schedule(from: start)
      if autoplay {
        playing = playNode()
      } else {
        playing = false
        pausedAt = start
      }
      updateNowPlayingTime()
      result(["duration": Double(f.length) / fileRate])
    } catch {
      file = nil
      result(FlutterError(code: "open", message: error.localizedDescription, details: nil))
    }
  }

  private func schedule(from seconds: Double) {
    guard let f = file else { return }
    let frame = AVAudioFramePosition(max(0, seconds) * fileRate)
    startFrame = min(frame, max(0, f.length - 1))
    let count = AVAudioFrameCount(max(0, f.length - startFrame))
    guard count > 0 else { return }
    let tok = token
    player.scheduleSegment(f, startingFrame: startFrame, frameCount: count, at: nil,
                           completionCallbackType: .dataPlayedBack) { [weak self] _ in
      DispatchQueue.main.async {
        guard let self = self, tok == self.token, self.playing else { return }
        self.playing = false
        self.send(["type": "ended"])
      }
    }
  }

  private func play() {
    guard file != nil else { return }
    startEngine()
    if !player.isPlaying {
      if pausedAt > 0 || !playing {
        token += 1
        player.stop()
        schedule(from: pausedAt)
      }
      playing = playNode()
    } else {
      playing = true
    }
    updateNowPlayingTime()
  }

  private func pause() {
    pausedAt = position()
    playing = false
    player.pause()
    updateNowPlayingTime()
  }

  private func stop() {
    token += 1
    playing = false
    player.stop()
    pausedAt = 0
  }

  private func seek(to pos: Double) {
    guard file != nil else { return }
    token += 1
    let was = playing
    player.stop()
    schedule(from: pos)
    pausedAt = pos
    if was { playing = playNode() }
    updateNowPlayingTime()
  }

  private func position() -> Double {
    if playing, let nt = player.lastRenderTime, let pt = player.playerTime(forNodeTime: nt) {
      return Double(startFrame + pt.sampleTime) / fileRate
    }
    return pausedAt
  }

  private func tick() {
    guard file != nil else { return }
    if eightD {
      let t = Date().timeIntervalSince(eightDStart)
      player.pan = max(-1, min(1, basePan + Float(sin(2 * Double.pi * t / eightDPeriod)) * 0.9))
    }
    send(["type": "pos", "pos": position(), "playing": playing])
  }

  // MARK: effets (égaliseur, mode scène, effets du Studio)
  private func configureEQ(gains: [Double], preamp: Double, stageBass: Double, stageAir: Double, on: Bool) {
    // fréquence, type, largeur (octaves) : les 6 bandes de la version PC, puis 2 bandes du mode scène
    let spec: [(Float, AVAudioUnitEQFilterType, Float)] = [
      (40, .lowShelf, 1.0), (120, .parametric, 1.7), (400, .parametric, 1.55), (1500, .parametric, 1.55),
      (5000, .parametric, 1.55), (12000, .highShelf, 1.0), (90, .lowShelf, 1.0), (6000, .highShelf, 1.0)]
    for (i, b) in eq.bands.enumerated() where i < spec.count {
      b.frequency = spec[i].0
      b.filterType = spec[i].1
      b.bandwidth = spec[i].2
      let g: Double = i < 6 ? (on && i < gains.count ? gains[i] : 0) : (i == 6 ? stageBass : stageAir)
      b.gain = Float(g)
      b.bypass = abs(g) < 0.05
    }
    eq.globalGain = Float(on ? preamp : 0) + Float(stageBass > 0 ? -stageBass / 2 : 0)
    eq.bypass = !(on || abs(stageBass) > 0.05 || abs(stageAir) > 0.05)
  }

  private func applyEffects(_ a: [String: Any]) {
    let gains = a["eqGains"] as? [Double] ?? [0, 0, 0, 0, 0, 0]
    configureEQ(gains: gains, preamp: a["eqPreamp"] as? Double ?? 0, stageBass: a["stageBass"] as? Double ?? 0,
                stageAir: a["stageAir"] as? Double ?? 0, on: a["eqOn"] as? Bool ?? false)
    // réverbe : salle du mode scène ou réverbe du Studio
    let revMix = a["reverbMix"] as? Double ?? 0
    if revMix > 0.5, let preset = AVAudioUnitReverbPreset(rawValue: a["reverbPreset"] as? Int ?? 4) {
      reverb.loadFactoryPreset(preset)
      reverb.wetDryMix = Float(min(100, revMix))
      reverb.bypass = false
    } else {
      reverb.wetDryMix = 0
      reverb.bypass = true
    }
    // écho des tribunes (mode scène)
    let echoMix = a["echoMix"] as? Double ?? 0
    if echoMix > 0.5 {
      delay.delayTime = min(2, max(0.05, a["echoTime"] as? Double ?? 0.4))
      delay.feedback = Float(a["echoFeedback"] as? Double ?? 8)
      delay.lowPassCutoff = 2500
      delay.wetDryMix = Float(min(100, echoMix))
      delay.bypass = false
    } else {
      delay.wetDryMix = 0
      delay.bypass = true
    }
    // vitesse vinyle (slowed / nightcore : tempo + hauteur), tempo seul, hauteur seule
    let rate = a["rate"] as? Double ?? 1
    varispeed.rate = Float(max(0.25, min(4, rate)))
    varispeed.bypass = abs(rate - 1) < 0.001
    let tempo = a["tempo"] as? Double ?? 1
    let pitch = a["pitch"] as? Double ?? 0
    timePitch.rate = Float(max(0.25, min(4, tempo)))
    timePitch.pitch = Float(pitch)
    timePitch.bypass = abs(tempo - 1) < 0.001 && abs(pitch) < 0.5
    // position gauche / droite (mode scène) et 8D (le son tourne autour de toi)
    basePan = Float(max(-1, min(1, a["pan"] as? Double ?? 0)))
    let was8D = eightD
    eightD = a["eightD"] as? Bool ?? false
    eightDPeriod = max(2, a["eightDPeriod"] as? Double ?? 8)
    if eightD && !was8D { eightDStart = Date() }
    if !eightD { player.pan = basePan }
  }

  // MARK: écran verrouillé / Centre de contrôle
  private func setupRemote() {
    let c = MPRemoteCommandCenter.shared()
    c.playCommand.addTarget { [weak self] _ in self?.send(["type": "remote", "cmd": "play"]); return .success }
    c.pauseCommand.addTarget { [weak self] _ in self?.send(["type": "remote", "cmd": "pause"]); return .success }
    c.togglePlayPauseCommand.addTarget { [weak self] _ in
      self?.send(["type": "remote", "cmd": "toggle"]); return .success
    }
    c.nextTrackCommand.addTarget { [weak self] _ in self?.send(["type": "remote", "cmd": "next"]); return .success }
    c.previousTrackCommand.addTarget { [weak self] _ in self?.send(["type": "remote", "cmd": "prev"]); return .success }
    c.changePlaybackPositionCommand.addTarget { [weak self] e in
      if let e = e as? MPChangePlaybackPositionCommandEvent {
        self?.send(["type": "remote", "cmd": "seek", "pos": e.positionTime])
      }
      return .success
    }
    c.skipForwardCommand.isEnabled = false
    c.skipBackwardCommand.isEnabled = false
  }

  private func setNowPlaying(_ a: [String: Any]) {
    var info: [String: Any] = [
      MPMediaItemPropertyTitle: a["title"] as? String ?? "",
      MPMediaItemPropertyArtist: a["artist"] as? String ?? "",
      MPMediaItemPropertyAlbumTitle: a["album"] as? String ?? "",
      MPMediaItemPropertyPlaybackDuration: a["duration"] as? Double ?? 0,
    ]
    if let art = a["art"] as? String, !art.isEmpty, let img = UIImage(contentsOfFile: art) {
      info[MPMediaItemPropertyArtwork] = MPMediaItemArtwork(boundsSize: img.size) { _ in img }
    }
    nowInfo = info
    updateNowPlayingTime()
  }

  private func updateNowPlayingTime() {
    guard !nowInfo.isEmpty else { return }
    nowInfo[MPNowPlayingInfoPropertyElapsedPlaybackTime] = position()
    nowInfo[MPNowPlayingInfoPropertyPlaybackRate] = playing ? 1.0 : 0.0
    MPNowPlayingInfoCenter.default().nowPlayingInfo = nowInfo
  }

  // MARK: événements du système
  @objc private func onInterruption(_ n: Notification) {
    guard let info = n.userInfo, let raw = info[AVAudioSessionInterruptionTypeKey] as? UInt,
          let type = AVAudioSession.InterruptionType(rawValue: raw) else { return }
    if type == .began {
      if playing {
        pause()
        send(["type": "interrupted"])
      }
    } else if let o = info[AVAudioSessionInterruptionOptionKey] as? UInt,
              AVAudioSession.InterruptionOptions(rawValue: o).contains(.shouldResume) {
      try? AVAudioSession.sharedInstance().setActive(true)
      send(["type": "remote", "cmd": "play"])
    }
  }

  @objc private func onRouteChange(_ n: Notification) {
    guard let raw = n.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt,
          let reason = AVAudioSession.RouteChangeReason(rawValue: raw) else { return }
    if reason == .oldDeviceUnavailable && playing {    // casque débranché : pause (comme les apps d'Apple)
      DispatchQueue.main.async {
        self.pause()
        self.send(["type": "remote", "cmd": "pause"])
      }
    }
  }

  @objc private func onConfigChange(_ n: Notification) {
    // nouvelle sortie (AirPods, enceinte…) : le moteur s'est arrêté, on le relance au même endroit
    DispatchQueue.main.async {
      guard let f = self.file else { return }
      let pos = self.position()
      let was = self.playing
      self.token += 1
      self.player.stop()
      self.wire(for: f.processingFormat)
      self.startEngine()
      self.schedule(from: pos)
      self.pausedAt = pos
      if was { self.playing = self.playNode() }
    }
  }

  @objc private func onReset(_ n: Notification) {
    DispatchQueue.main.async {
      try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .default, options: [])
      try? AVAudioSession.sharedInstance().setActive(true)
      self.onConfigChange(n)
    }
  }
}
