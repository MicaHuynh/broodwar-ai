namespace MicaptBot.Core;

/// <summary>
/// Picks the worker that trades fields with one the game moved off its busy field
/// (docs/decisions/0048, 0051): the game sends a worker that reaches a busy field to a free one
/// nearby; the worker keeps the free field and one of that field's workers takes its place,
/// so every field keeps its count.
/// </summary>
public static class FieldSwap
{
    /// <param name="workerId">The worker the game moved.</param>
    /// <param name="toField">The field the game sent it to.</param>
    /// <param name="fieldOf">Each worker's field.</param>
    /// <param name="carrying">Whether each worker carries minerals, as last seen.</param>
    /// <returns>
    /// A worker of <paramref name="toField"/> other than <paramref name="workerId"/>: one that carries
    /// minerals first, since it heads to the depot anyway, the lowest id within each group; or -1 when none.
    /// </returns>
    public static int PickPartner(int workerId, int toField, IReadOnlyDictionary<int, int> fieldOf,
        IReadOnlyDictionary<int, bool> carrying)
    {
        var best = -1;
        var bestCarries = false;
        foreach (var (id, field) in fieldOf)
        {
            if (id == workerId || field != toField) continue;

            var carries = carrying.TryGetValue(id, out var c) && c;
            if (best >= 0 && (bestCarries && !carries || bestCarries == carries && id > best)) continue;
            best = id;
            bestCarries = carries;
        }

        return best;
    }
}