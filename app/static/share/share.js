// The first page of the recorded website: the haveli behind the title.
import('../chupke/world.js').then(({ World }) => new World(document.querySelector('#world'), { reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches }).setLevel('sleeping')).catch(console.error);
