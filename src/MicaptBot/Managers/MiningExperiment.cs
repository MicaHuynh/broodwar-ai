using BWAPI.NET;
using MicaptBot.Core;
using MicaptBot.Logging;

namespace MicaptBot.Managers;

/// <summary>
/// Builds up to the configured number of workers, spreads them over the mineral fields
/// (nearest first), records every trip and leaves the match at the configured frame.
/// E0 measures with this; E5 adds extra commands through the config flags.
/// </summary>
public sealed class MiningExperiment : IExperiment
{
    private const int CommandCooldownFrames = 8;
    private const int WorkerCost = 50;

    // Workers that are not needed wait this far from the depot.
    private const int BenchDistance = 8 * 32;

    // Pixels a probe moves per frame at full speed (BWAPI UnitType Probe, top speed 4.92).
    private const double ProbeTopSpeed = 4.92;

    private readonly ExperimentConfig _config;
    private readonly RunLog _log;
    private readonly StartBase _base;
    private readonly WorkerEventTracker _events;
    private readonly TripTracker _trips = new();
    private readonly CargoWatcher _cargo = new();
    private readonly DetourTracker _detours = new();
    private readonly RouteTracker _routes = new();
    private readonly HashSet<int> _returnPending = new();
    private readonly Dictionary<int, PatchMetrics> _assigned = new();
    private readonly Dictionary<int, Unit> _minerals = new();
    private readonly Dictionary<int, int> _lastCommandFrame = new();
    private readonly HashSet<int> _benched = new();
    private readonly string _mapHash;
    private readonly string _race;

    private int _lastTrainFrame;
    private int _commands;
    private int? _gathered2000, _gathered4000, _frame500, _frame1000;
    private bool _finished;
    private int? _enemySeenFrame;
    private readonly string _enemyRace;
    private readonly string _startClock;
    private readonly int[]? _preferred; // field indexes, from config.PatchOrder
    private readonly ArrivalResend? _resend;
    private readonly FieldHold? _hold;
    private readonly FirstApproach? _approach;
    private readonly HashSet<int> _approachDone = new(); // workers that mined or got their waypoint
    private readonly Dictionary<int, int> _fieldOf = new(); // reused when a swap looks for a partner
    private readonly Dictionary<int, bool> _carrying = new(); // last seen cargo of each worker
    private readonly Dictionary<int, int> _lastTarget = new(); // last frame's target of each worker
    private readonly Dictionary<int, PatchMetrics> _patchById = new();
    private readonly SupplyBuilder? _supply;
    private readonly DetourSettings? _detour; // the config's detour, with the mineral-path fields added
    private readonly Dictionary<int, int> _pathPixels = new(); // fields that use the mineral-path trick, and where they turn
    private readonly ReturnTrick? _returnTrick;
    private readonly CoopDriver? _coop;
    private readonly List<Unit> _completed = new();

    public MiningExperiment(Game game, RunLog log, ExperimentConfig config)
    {
        _config = config;
        _log = log;
        _events = new WorkerEventTracker(log.RunId);
        _mapHash = game.MapHash();
        _race = game.Self().GetRace().ToString();
        _enemyRace = game.Enemy()?.GetRace().ToString() ?? "";
        _base = StartBases.Read(game).FirstOrDefault(b => b.IsOwn)
            ?? throw new InvalidOperationException("No base found at our start position");

        _startClock = BaseSurvey.DescribeBase(game, _base).Clock;
        _preferred = config.PatchOrder is { } order ? Array.ConvertAll(order, rank => rank - 1) : null;
        if (config.ResendLeadFrames is { } lead)
            _resend = new ArrivalResend(lead, config.ResendLearned ? null : lead * ProbeTopSpeed);
        if (config.Hold is { } hold) _hold = new FieldHold(hold.Pixels, hold.ReleaseLeadFrames, hold.StintFrames, hold.SpamEveryFrames, hold.ByTimer,
            hold.QuickChangeFrames, hold.MinWaitFrames, hold.ByBeat, hold.OnlySwitched);
        if (config.FirstApproachPixels is { } pixels) _approach = new FirstApproach(pixels);
        if (config.Supply is { } supply) _supply = new SupplyBuilder(game, supply, _base.Start);
        _detour = WithMineralPath(config.Detour);
        if (config.ReturnTrick is { } returnTrick) _returnTrick = new ReturnTrick(returnTrick);
        foreach (var mineral in _base.Base.Minerals) _minerals[mineral.Unit.GetID()] = mineral.Unit;
        foreach (var patch in _base.Patches) _patchById[patch.Patch.Id] = patch;
        if (config.CoopQueue is { } coop) _coop = new CoopDriver(coop, _base, _minerals, log);
        WritePatches(game);
    }

    public void OnFrame(Game game)
    {
        if (_finished) return;

        var self = game.Self();
        var frame = game.GetFrameCount();
        var gathered = self.GatheredMinerals();
        var workerCount = 0;
        _completed.Clear();

        foreach (var unit in self.GetUnits())
        {
            if (!unit.GetUnitType().IsWorker()) continue;

            workerCount++;
            if (unit.IsCompleted()) _completed.Add(unit);
        }

        if (_supply != null) StepSupply(game, frame, gathered);
        _coop?.BeginFrame(_completed);
        foreach (var unit in _completed)
            if (_supply == null || !_supply.Holds(unit.GetID())) Handle(unit, frame, gathered);

        if (workerCount < _config.Workers) Train(self, frame);
        Track(frame, gathered);

        if (frame < _config.Frames) return;

        Finish(frame, gathered, complete: true);
        game.LeaveGame();
    }

    /// <summary>A run in which the enemy showed up is kept, but flagged in runs.csv.</summary>
    public void EnemySeen(int frame) => _enemySeenFrame ??= frame;

    public void Forget(int unitId)
    {
        _events.Forget(unitId);
        _trips.Forget(unitId);
        _cargo.Forget(unitId);
        _detours.Finish(unitId);
        _routes.Forget(unitId);
        _resend?.Forget(unitId);
        _hold?.Forget(unitId);
        _approach?.Finish(unitId);
        _approachDone.Remove(unitId);
        _returnPending.Remove(unitId);
        _coop?.Forget(unitId);
        _assigned.Remove(unitId);
        _carrying.Remove(unitId);
        _lastTarget.Remove(unitId);
        _lastCommandFrame.Remove(unitId);
    }

    /// <summary>Writes runs.csv if the match ended before the configured frame.</summary>
    public void EndEarly(Game game)
    {
        if (!_finished) Finish(game.GetFrameCount(), game.Self().GatheredMinerals(), complete: false);
    }

    private void Handle(Unit worker, int frame, int gathered)
    {
        var id = worker.GetID();
        var coopOrder = default(CoopOrder);
        if (_coop != null)
        {
            coopOrder = _coop.Step(worker, UnitSnapshots.Of(worker), frame);
            _assigned[id] = _coop.FieldOf(id);
        }

        if (!_assigned.TryGetValue(id, out var patch))
        {
            if (_benched.Contains(id)) return;

            patch = Assign(worker);
            if (patch == null) return;
        }

        var snapshot = UnitSnapshots.Of(worker);
        if (_config.Track)
            _log.AddRow("track.csv", TrackCsv.Header,
                TrackCsv.Row(_log.RunId, frame, patch.Patch.Id, snapshot, UnitSnapshots.Motion(worker)));

        var line = _events.Observe(frame, snapshot, gathered);
        if (line != null) _log.AddEvent(line);

        var trip = _trips.Observe(frame, snapshot, patch.Patch.Id);
        if (trip != null)
            _log.AddRow("trips.csv", TripCsv.Header, TripCsv.Row(_log.RunId, _base.StartId, patch, trip));

        if (_coop != null)
        {
            Cooperate(worker, patch, snapshot, coopOrder, frame, gathered);
            return;
        }

        var change = _cargo.Observe(id, snapshot.Carrying);
        _carrying[id] = snapshot.Carrying;
        var lastTarget = _lastTarget.TryGetValue(id, out var target) ? target : -1;
        _lastTarget[id] = snapshot.TargetId;
        if (_config.SwapOnRetarget && lastTarget == patch.Patch.Id && Swap(patch, snapshot, frame, gathered))
            patch = _assigned[id];
        if (Return(worker, patch, snapshot, frame, gathered)) return;
        if (Approach(worker, patch, snapshot, frame, gathered)) return;
        if (Hold(worker, patch, snapshot, frame, gathered)) return;
        if (Resend(worker, patch, snapshot, frame, gathered)) return;
        if (_detour is { } detour
            && (Route(worker, patch, snapshot, detour, change, frame, gathered)
                || Detour(worker, patch, snapshot, detour, change, frame, gathered))) return;

        // The game refuses the order while the mining animation cannot be interrupted,
        // so it is tried every frame until it is accepted.
        if (change == CargoChange.PickedUp && _config.ReturnOnPickup) _returnPending.Add(id);
        if (!snapshot.Carrying) _returnPending.Remove(id);
        if (_returnPending.Contains(id) && worker.ReturnCargo())
        {
            _returnPending.Remove(id);
            Commanded(frame, snapshot, gathered);
            return;
        }

        if (change == CargoChange.Delivered && _config.RegatherOnDelivery)
        {
            if (worker.Gather(_minerals[patch.Patch.Id])) Commanded(frame, snapshot, gathered);
            return;
        }

        if (!_config.LockMinerals && !worker.IsIdle()) return;
        if (!MineralLock.NeedsGather(snapshot, patch.Patch.Id, worker.IsIdle())) return;
        if (_lastCommandFrame.TryGetValue(id, out var last) && frame - last < CommandCooldownFrames) return;
        if (worker.Gather(_minerals[patch.Patch.Id])) Commanded(frame, snapshot, gathered);
    }

    private void Cooperate(Unit worker, PatchMetrics home, WorkerSnapshot snapshot, CoopOrder order, int frame, int gathered)
    {
        if (Return(worker, home, snapshot, frame, gathered) || order.Kind == CoopOrderKind.None) return;
        if (order.Repeat && _lastCommandFrame.TryGetValue(snapshot.WorkerId, out var last) && frame - last < CommandCooldownFrames) return;
        if (_coop!.Send(worker, order)) Commanded(frame, snapshot, gathered);
    }

    /// <returns>True while the return trick owns the worker, so no other order is given.</returns>
    private bool Return(Unit worker, PatchMetrics home, WorkerSnapshot snapshot, int frame, int gathered)
    {
        if (_returnTrick == null) return false;

        var id = snapshot.WorkerId;
        if (!snapshot.Carrying)
        {
            _returnTrick.Delivered(id);
            return false;
        }

        var gap = ReturnTrick.Gap(_base.Depot, snapshot.X, snapshot.Y);
        var action = _returnTrick.Decide(id, snapshot.Carrying, snapshot.Order, gap, frame, home.DistanceRank);
        var accepted = action switch
        {
            ReturnAction.ReturnCargo => worker.ReturnCargo(),
            ReturnAction.MoveToCenter => worker.Move(new Position(_base.Depot.CenterX, _base.Depot.CenterY)),
            ReturnAction.ReturnAndQueueGather => worker.ReturnCargo() && QueueAfterReturn(worker, home),
            ReturnAction.QueueOnly => QueueAfterReturn(worker, home),
            _ => false,
        };
        if (accepted)
        {
            _returnTrick.Ordered(id, action, frame);
            Commanded(frame, snapshot, gathered);
        }

        return _returnTrick.Owns(id) || accepted;
    }

    private bool QueueAfterReturn(Unit worker, PatchMetrics home) => _returnTrick!.Queued switch
    {
        "stop" => worker.Stop(true),
        "move" => worker.Move(new Position(home.Patch.Box.CenterX, home.Patch.Box.CenterY), true),
        _ => worker.Gather(_minerals[home.Patch.Id], true),
    };

    // A worker the game moved counts only when it was at its own field: the game moves it on arrival.
    // A mining worker stands about 45 pixels from the field's center.
    private const double SwapArrivedPixels = 64;

    /// <summary>Called only when the worker's target was its own field one frame ago: the game just moved it.</summary>
    /// <returns>True when the worker now belongs to the field the game sent it to.</returns>
    private bool Swap(PatchMetrics home, WorkerSnapshot snapshot, int frame, int gathered)
    {
        var id = snapshot.WorkerId;
        if (snapshot.Carrying || snapshot.Order != "MoveToMinerals" || snapshot.TargetId == home.Patch.Id) return false;
        if (!_patchById.TryGetValue(snapshot.TargetId, out var target)) return false;
        if (_detours.IsOnDetour(id) || _routes.IsActive(id)) return false;
        var box = home.Patch.Box;
        var distance = Math.Sqrt(Math.Pow(snapshot.X - box.CenterX, 2) + Math.Pow(snapshot.Y - box.CenterY, 2));
        if (distance > SwapArrivedPixels) return false;

        _fieldOf.Clear();
        foreach (var (worker, field) in _assigned) _fieldOf[worker] = field.Patch.Id;
        var partner = FieldSwap.PickPartner(id, target.Patch.Id, _fieldOf, _carrying);
        if (partner < 0) return false;

        _assigned[id] = target;
        _assigned[partner] = home;
        _log.AddEvent(_events.Format(frame, "swap", snapshot, gathered));
        return true;
    }

    /// <returns>True while the first approach owns the worker, so no other order is given.</returns>
    private bool Approach(Unit worker, PatchMetrics home, WorkerSnapshot snapshot, int frame, int gathered)
    {
        if (_approach == null) return false;

        var id = snapshot.WorkerId;
        var mining = snapshot.Order == "MiningMinerals";
        _approach.Observe(id, home.Patch.Id, mining, snapshot.X, snapshot.Y);
        if (_approach.IsApproaching(id))
        {
            if (_approach.Arrived(id, snapshot.X, snapshot.Y, worker.IsIdle()) && worker.Gather(_minerals[home.Patch.Id]))
            {
                _approach.Finish(id);
                Commanded(frame, snapshot, gathered);
            }

            return true;
        }

        if (mining) _approachDone.Add(id);
        if (_approachDone.Contains(id) || snapshot.Carrying) return false;
        if (_approach.Start(id, home.Patch.Id, snapshot.X, snapshot.Y) is not { } point) return false;

        _approachDone.Add(id);
        if (worker.Move(new Position(point.X, point.Y))) Commanded(frame, snapshot, gathered);
        else _approach.Finish(id);
        return true;
    }

    /// <returns>True while the hold owns the worker, so no other order is given.</returns>
    private bool Hold(Unit worker, PatchMetrics home, WorkerSnapshot snapshot, int frame, int gathered)
    {
        if (_hold == null) return false;

        var id = snapshot.WorkerId;
        _hold.ObserveMiner(home.Patch.Id, id, snapshot.Order == "MiningMinerals", frame, worker.GetOrderTimer());
        var box = home.Patch.Box;
        var distance = Math.Sqrt(Math.Pow(snapshot.X - box.CenterX, 2) + Math.Pow(snapshot.Y - box.CenterY, 2));
        var switched = snapshot.TargetId >= 0 && snapshot.TargetId != home.Patch.Id;
        switch (_hold.Decide(id, home.Patch.Id, snapshot.Order, snapshot.Carrying, distance, frame, switched))
        {
            case HoldDecision.Hold:
                if (worker.Stop()) Commanded(frame, snapshot, gathered);
                else _hold.Forget(id); // try again next frame
                return true;
            case HoldDecision.Keep:
                return true;
            case HoldDecision.Regather:
            case HoldDecision.Release:
                if (worker.Gather(_minerals[home.Patch.Id])) Commanded(frame, snapshot, gathered);
                _resend?.Sent(id); // the hold has timed this approach; no arrival resend after it
                return true;
            default:
                return false;
        }
    }

    /// <returns>True when the gather was ordered again this frame.</returns>
    private bool Resend(Unit worker, PatchMetrics home, WorkerSnapshot snapshot, int frame, int gathered)
    {
        if (_resend == null || _detours.IsOnDetour(snapshot.WorkerId)) return false;
        if (snapshot.TargetId != home.Patch.Id && snapshot.Order != "ResetCollision") return false;
        if (!_resend.Observe(snapshot.WorkerId, home.Patch.Id, snapshot.Order, snapshot.Carrying, snapshot.X, snapshot.Y, frame))
            return false;
        if (!worker.Gather(_minerals[home.Patch.Id])) return false;

        _resend.Sent(snapshot.WorkerId);
        Commanded(frame, snapshot, gathered);
        return true;
    }

    /// <returns>True while the detour owns the worker, so no other order is given.</returns>
    private bool Detour(Unit worker, PatchMetrics home, WorkerSnapshot snapshot, DetourSettings detour,
        CargoChange change, int frame, int gathered)
    {
        var id = snapshot.WorkerId;
        if (change == CargoChange.Delivered && detour.AppliesTo(home.DistanceRank))
        {
            if (!SendOnDetour(worker, snapshot, detour, home.DistanceRank)) return false;

            _detours.Start(id, snapshot.X, snapshot.Y, frame);
            Commanded(frame, snapshot, gathered);
            return true;
        }

        if (!_detours.IsOnDetour(id)) return false;

        var resume = _pathPixels.TryGetValue(home.DistanceRank, out var turnPixels)
            ? worker.GetDistance(_minerals[home.Patch.Id]) < turnPixels
                || frame - _detours.StartFrame(id) >= MineralPathTimeoutFrames
            : _detours.ShouldResume(id, snapshot.X, snapshot.Y, frame, detour.ResumePixels, detour.ResumeFrames);
        if (resume && worker.Gather(_minerals[home.Patch.Id]))
        {
            _detours.Finish(id);
            Commanded(frame, snapshot, gathered);
        }

        return true;
    }

    // A worker on the mineral path turns to its own field by then even if it never got close.
    private const int MineralPathTimeoutFrames = 120;

    /// <summary>Adds a via field for every field that has a mineral-path waypoint and no detour of its own.</summary>
    private DetourSettings? WithMineralPath(DetourSettings? detour)
    {
        if (_config.MineralPathPixels == null && _config.MineralPathByRank == null) return detour;

        var via = detour?.ViaByRank != null ? new Dictionary<int, int>(detour.ViaByRank) : new Dictionary<int, int>();
        if (_config.MineralPathByRank is { } steps)
        {
            foreach (var (rank, step) in steps)
            {
                if (rank > _base.Patches.Count || step.Via > _base.Patches.Count || !via.TryAdd(rank, step.Via)) continue;

                _pathPixels[rank] = step.Pixels;
            }
        }
        else if (_config.MineralPathPixels is { } pixels)
        {
            AddPaperWaypoints(via, pixels);
        }

        Console.WriteLine("Mineral path, field rank -> via rank: "
            + string.Join(", ", _pathPixels.Keys.Order().Select(r => $"{r}->{via[r]}")));
        return (detour ?? new DetourSettings()) with { ViaByRank = via };
    }

    private void AddPaperWaypoints(Dictionary<int, int> via, int pixels)
    {
        var centers = _base.Patches.Select(p => ((double)p.Patch.Box.CenterX, (double)p.Patch.Box.CenterY)).ToList();
        for (var i = 0; i < centers.Count; i++)
        {
            var rank = _base.Patches[i].DistanceRank;
            var waypoint = MineralPath.Waypoint(_base.Depot.CenterX, _base.Depot.CenterY, centers, i);
            if (waypoint < 0 || via.ContainsKey(rank)) continue;

            via[rank] = _base.Patches[waypoint].DistanceRank;
            _pathPixels[rank] = pixels;
        }
    }

    private bool SendOnDetour(Unit worker, WorkerSnapshot snapshot, DetourSettings detour, int homeRank)
    {
        if (detour.ViaFor(homeRank) is not { } rank)
            return worker.Move(new Position(snapshot.X + detour.MoveX, snapshot.Y + detour.MoveY));

        return SendTo(worker, rank);
    }

    private bool SendTo(Unit worker, int rank)
    {
        // A geyser without a refinery cannot be gathered, so it is right-clicked.
        if (rank == DetourSettings.ViaGeyser)
            return _base.Base.Geysers.Count > 0 && worker.RightClick(_base.Base.Geysers[0].Unit);

        return worker.Gather(_minerals[_base.Patches[rank - 1].Patch.Id]);
    }

    /// <returns>True while the worker is on a route, so no other order is given.</returns>
    private bool Route(Unit worker, PatchMetrics home, WorkerSnapshot snapshot, DetourSettings detour,
        CargoChange change, int frame, int gathered)
    {
        var id = snapshot.WorkerId;
        if (change == CargoChange.Delivered && detour.RouteFor(home.DistanceRank) is { } steps)
            _routes.Start(id, steps, snapshot.X, snapshot.Y, frame);

        if (_routes.Due(id, frame) is not { } due) return _routes.IsActive(id);

        var sent = due.Step is { X: { } dx, Y: { } dy }
            ? worker.Move(new Position(due.X + dx, due.Y + dy))
            : SendTo(worker, due.Step.Via ?? home.DistanceRank);
        if (sent)
        {
            _routes.Sent(id, frame);
            Commanded(frame, snapshot, gathered);
        }

        return true;
    }

    private void Commanded(int frame, WorkerSnapshot worker, int gathered)
    {
        _lastCommandFrame[worker.WorkerId] = frame;
        _commands++;
        _log.AddEvent(_events.Format(frame, "command", worker, gathered));
    }

    /// <returns>The patch now assigned to the worker, or null when it was sent to wait.</returns>
    private PatchMetrics? Assign(Unit worker)
    {
        var id = worker.GetID();
        if (_assigned.Count < _config.Workers)
        {
            var workers = new int[_base.Patches.Count];
            foreach (var taken in _assigned.Values) workers[taken.DistanceRank - 1]++;
            var index = PatchPicker.Pick(workers, _config.FirstPatchRank - 1, _preferred, _config.PatchOrderOnly);
            if (index >= 0) return _assigned[id] = _base.Patches[index];
        }

        var depot = new Position(_base.Depot.CenterX, _base.Depot.CenterY);
        worker.Move(BaseGeometry.Opposite(depot, StartBases.MineralCenter(_base.Patches), BenchDistance));
        _benched.Add(id);
        return null;
    }

    private void StepSupply(Game game, int frame, int gathered)
    {
        var step = _supply!.Step(game, frame, _completed, out var builder);
        if (step == null || builder == null) return;

        // The builder leaves mining: its trip in progress must not be counted.
        if (step == "supply_pick") Forget(builder.GetID());
        if (step == "supply_command") _commands++;
        _log.AddEvent(_events.Format(frame, step, UnitSnapshots.Of(builder), gathered));
    }

    private void Train(Player self, int frame)
    {
        var pending = _supply is { Pending: true };
        if (!SupplyPlan.CanTrain(self.Minerals(), WorkerCost, pending, _supply?.Cost ?? 0)
            || frame - _lastTrainFrame < CommandCooldownFrames) return;

        var depotType = self.GetRace().GetResourceDepot();
        foreach (var unit in self.GetUnits())
        {
            if (unit.GetUnitType() != depotType || unit.IsTraining()) continue;

            if (unit.Train(self.GetRace().GetWorker())) _lastTrainFrame = frame;
            return;
        }
    }

    private void Track(int frame, int gathered)
    {
        if (frame >= 2000) _gathered2000 ??= gathered;
        if (frame >= 4000) _gathered4000 ??= gathered;
        if (gathered >= 500) _frame500 ??= frame;
        if (gathered >= 1000) _frame1000 ??= frame;
    }

    private void Finish(int frame, int gathered, bool complete)
    {
        _finished = true;
        var summary = new RunSummary(
            _log.RunId, _config.Experiment, _config.Variant, _mapHash, _base.StartId, _race,
            _config.Workers, frame, complete, _gathered2000, _gathered4000, gathered, _frame500, _frame1000,
            _trips.Deliveries, _commands, _log.BotVersion, _log.GitDirty, _enemyRace, _enemySeenFrame, _startClock);

        _log.AddRow("runs.csv", RunSummary.Header, summary.Row());
        _log.Flush();
        Console.WriteLine(
            $"{_config.Experiment}/{_config.Variant}: frame {frame}, gathered {gathered}, expected {summary.GatheredExpected}");
    }

    private void WritePatches(Game game)
    {
        var csv = new SurveyCsv(game.MapFileName(), _mapHash, _log.RunId);
        var row = BaseSurvey.DescribeBase(game, _base);
        _log.WriteCsv("patches.csv", SurveyCsv.PatchesHeader, _base.Patches.Select(p => csv.Patch(row, p)));
    }
}
