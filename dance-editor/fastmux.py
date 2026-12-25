"""Interleave complete, already-encoded samples from two internal FFmpeg files.

Only supports one contiguous media block per input, no reordered pictures,
constant video rate and version-zero time headers. Other layouts use FFmpeg.
"""
from bisect import bisect_left
from itertools import accumulate
from math import ceil
from struct import pack, unpack_from, iter_unpack


def require(ok):
    if not ok:
        raise ValueError("Unsupported MP4 layout")


def u32(data, pos=0):
    return unpack_from(">I", data, pos)[0]


def atom(name, body):
    return pack(">I4s", len(body)+8, name) + body


def children(body):
    pos = 0
    result = {}
    while pos < len(body):
        n, key = unpack_from(">I4s", body, pos)
        require(8 <= n <= len(body)-pos and key not in result)
        result[key] = body[pos+8:pos+n]
        pos += n
    return result


def join(parts):
    return b"".join(atom(k, v) for k, v in parts.items())


def integers(values):
    return pack(">%dI" % len(values), *values)


def table(rows):
    return integers([0, len(rows)]) + b"".join(integers(row) for row in rows)


def patch(data, pos, value):
    require(data[0] == 0 and len(data) >= pos+4)
    return data[:pos] + integers([value]) + data[pos+4:]


class Track:
    def __init__(self, f, kind):
        end = f.seek(0, 2)
        f.seek(0)
        seen = set()
        while f.tell() < end:
            pos = f.tell()
            size, tag = unpack_from(">I4s", f.read(8))
            require(8 <= size <= end-pos and tag not in seen)
            seen.add(tag)
            if tag == b'mdat':
                self.start, self.size = pos+8, size-8
            elif tag in (b'ftyp', b'moov'):
                require(size < 64*1024**2)
                data = f.read(size-8)
                if tag == b'ftyp':
                    self.ftyp = atom(tag, data)
                else:
                    self.movie = children(data)
            f.seek(pos+size)
        require({b'mdat',b'moov',b'ftyp'} <= seen)
        self.track = children(self.movie[b'trak'])
        self.media = children(self.track[b'mdia'])
        self.info = children(self.media[b'minf'])
        self.samples = children(self.info[b'stbl'])
        self.scale = u32(self.media[b'mdhd'], 12)
        require(self.media[b'hdlr'][8:12] == kind and self.scale > 0)
        require(u32(self.movie[b'mvhd'], 12) == 1000)
        require(u32(self.samples[b'stco'], 4) >= 1 and u32(self.samples[b'stco'], 8) == self.start)
        sizes = self.samples[b'stsz']
        count = u32(sizes, 8)
        require(0 < count <= 2000000 and u32(sizes, 4) == 0)
        self.sizes = [n for n, in iter_unpack(">I", sizes[12:])]
        require(len(self.sizes) == count and sum(self.sizes) == self.size)
        self.edges = list(accumulate(self.sizes, initial=0))
        self.offsets, self.chunks = [], []

    def chunk(self, offset, count):
        if not self.chunks or self.chunks[-1][1] != count:
            self.chunks.append((len(self.offsets)+1, count, 1))
        self.offsets.append(offset)

    def build(self, base):
        self.samples.pop(b'stco', None)
        self.samples[b'co64'] = integers([0, len(self.offsets)]) + b''.join(
            pack(">Q", base+x) for x in self.offsets)
        self.samples[b'stsc'] = table(self.chunks)
        self.info[b'stbl'] = join(self.samples)
        self.media[b'minf'] = join(self.info)
        self.track[b'mdia'] = join(self.media)
        return atom(b'trak', join(self.track))


def assemble(root, fps, length, spans, progress, cancel):
    """spans is an iterator of (first frame, number of frames) in playback order."""
    with (root/'cycle.mp4').open('rb') as vf, (root/'tracks.m4a').open('rb') as af:
        v, a = Track(vf, b'vide'), Track(af, b'soun')
        require(v.size <= 192*1024**2 and v.scale % fps == 0)
        require(set(v.samples) <= {b'stsd',b'stts',b'stss',b'stsc',b'stsz',b'stco'})
        require(v.samples[b'stts'] == table([(len(v.sizes), v.scale//fps)]))
        require(u32(v.track[b'tkhd'],12)==1)
        a.track[b'tkhd'] = patch(a.track[b'tkhd'],12,2)
        times = [0]
        for count, delta in iter_unpack(">II", a.samples[b'stts'][8:]):
            require(len(times)+count <= len(a.sizes)+1 and delta > 0)
            start = times[-1]
            times.extend(start+i*delta for i in range(1,count+1))
        require(len(times)==len(a.edges))
        keys = {n-1 for n, in iter_unpack(">I",v.samples[b'stss'][8:])}
        frames = ceil(length*fps-1e-6)
        require(0 < frames < 1000000)
        index, sync, writes = [], [], []
        offset = audio = 0
        for first, number in spans:
            if len(index) >= frames:
                break
            last = first+min(number,frames-len(index))
            require(first in keys and first < last <= len(v.sizes))
            for lo in range(first,last,fps):
                hi = min(lo+fps,last)
                v.chunk(offset,hi-lo)
                sync.extend((len(index)+i-lo+1,) for i in range(lo,hi) if i in keys)
                index.extend(v.sizes[lo:hi])
                offset += v.edges[hi]-v.edges[lo]
                stop = len(a.sizes) if len(index)==frames else min(len(a.sizes),
                       bisect_left(times,len(index)*a.scale/fps))
                if stop>audio:
                    a.chunk(offset,stop-audio)
                size = a.edges[stop]-a.edges[audio]
                writes.append((v.edges[lo],v.edges[hi],size))
                audio = stop
                offset += size
        require(len(index)==frames and audio==len(a.sizes))
        ms = ceil(frames*1000/fps)
        v.track.pop(b'edts',None)
        v.track[b'tkhd'] = patch(v.track[b'tkhd'],20,ms)
        v.media[b'mdhd'] = patch(v.media[b'mdhd'],16,frames*(v.scale//fps))
        v.samples[b'stts'] = table([(frames,v.scale//fps)])
        v.samples[b'stss'] = table(sync)
        v.samples[b'stsz'] = integers([0,0,frames])+integers(index)
        header = patch(v.movie[b'mvhd'],16,max(ms,u32(a.track[b'tkhd'],20)))
        header = atom(b'mvhd',header[:-4]+integers([3]))
        def movie(base):
            return atom(b'moov', header+v.build(base)+a.build(base))
        base = len(v.ftyp)+len(movie(0))+16
        vf.seek(v.start)
        data = memoryview(vf.read(v.size))
        af.seek(a.start)
        require(len(data)==v.size)
        with (root/'result.mp4').open('wb',buffering=4*1024**2) as out:
            out.write(v.ftyp+movie(base)+pack(">I4sQ",1,b'mdat',offset+16))
            last = -1
            for i,(lo,hi,size) in enumerate(writes):
                if cancel:
                    cancel.check()
                out.write(data[lo:hi])
                out.write(af.read(size))
                pct = int(i*99/len(writes))
                if pct!=last:
                    progress(f"Ghi MP4 trực tiếp · {pct}%")
                    last = pct
            require(out.tell()==base+offset)
