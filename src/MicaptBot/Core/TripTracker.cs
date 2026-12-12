namespace MicaptBot.Core;

/// <summary>
/// Follows workers frame by frame and splits their trips into phases by order
/// (docs/decisions/0002). Must be called once per worker per frame.
/// </summary>
public sealed class TripTracker
{
    private sealed class State
    {
        public bool Carrying;
        public int StartFrame = -1;
        public int Index;
        public int Move, Wait, Mine, Return, Other, Retargets;
    }

    private readonly Dictionary<int, State> _workers = new();

    public int Deliveries { get; private set; }

    /// <returns>The trip that just ended, or null. The part before the first delivery is not a trip.</returns>
    public Trip? Observe(int frame, WorkerSnapshot worker, int patchId)
    {
        if (!_workers.TryGetValue(worker.WorkerId, out var state))
            _workers[worker.WorkerId] = state = new State { Carrying = worker.Carrying };

        var delivered = state.Carrying && !worker.Carrying;
        state.Carrying = worker.Carrying;

        Trip? finished = null;
        if (delivered)
        {
            Deliveries++;
            if (state.StartFrame >= 0)
                finished = new Trip(
                    worker.WorkerId, patchId, ++state.Index, state.StartFrame, frame,
                    state.Move, state.Wait, state.Mine, state.Return, state.Other, state.Retargets);

            state.StartFrame = frame;
            state.Move = state.Wait = state.Mine = state.Return = state.Other = state.Retargets = 0;
        }

        // The frame of the delivery counts towards the new trip.
        Count(state, worker, patchId);
        return finished;
    }

    public void Forget(int workerId) => _workers.Remove(workerId);

    private static void Count(State state, WorkerSnapshot worker, int patchId)
    {
        switch (worker.Order)
        {
            case "MoveToMinerals":
                state.Move++;
                if (worker.TargetId >= 0 && worker.TargetId != patchId) state.Retargets++;
                break;
            case "WaitForMinerals":
                state.Wait++;
                break;
            case "MiningMinerals":
                state.Mine++;
                break;
            case "ResetCollision":
            case "ReturnMinerals":
                state.Return++;
                break;
            default:
                state.Other++;
                break;
        }
    }
}
