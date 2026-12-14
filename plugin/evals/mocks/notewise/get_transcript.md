---
expect:
  video_id: string
  part: number
---

{"video_id": "abc123DEF45", "language": "en", "part": 1, "title": "Binary search", "start": 0, "end": 180, "total_parts": 1, "next_part": null, "url": "https://www.youtube.com/watch?v=abc123DEF45&t=0s", "text": "[0:00] binary search finds a value in a sorted list by halving the range each step\n[0:35] keep two indexes low and high and look at the middle element\n[1:10] if the middle is smaller than the target set low to mid plus one otherwise set high to mid minus one\n[1:55] it takes logarithmic time but the list must be sorted first\n[2:20] in languages with fixed width integers compute mid as low plus high minus low over two to avoid overflow"}
