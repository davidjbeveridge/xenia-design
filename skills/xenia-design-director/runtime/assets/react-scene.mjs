/* The host supplies React; this portable seam never installs or imports a provider. */
export function createReactScene(React, defaults = {}) {
  if (!React || typeof React.createElement !== "function" || typeof React.useEffect !== "function" || typeof React.useRef !== "function" || typeof React.useState !== "function") {
    throw new TypeError("React factory with hooks is required");
  }
  return function ReactScene({scene = defaults.scene, reducedMotion = defaults.reducedMotion} = {}) {
    const stage = React.useRef(null);
    const objects = React.useRef({});
    const player = React.useRef(null);
    const [state, setState] = React.useState("");
    const [motion, setMotion] = React.useState(() => !!reducedMotion);
    React.useEffect(() => setMotion(!!reducedMotion), [reducedMotion]);
    React.useEffect(() => {
      let disposed = false;
      if (!scene || !stage.current) return undefined;
      import("./scene-player.mjs").then(({ScenePlayer}) => {
        if (disposed || !stage.current) return;
        const nextPlayer = new ScenePlayer(scene, stage.current, {
          dom: objects.current,
          reducedMotion: motion,
          render(next) { setState(next.state); },
        });
        player.current = nextPlayer;
        nextPlayer.render();
      });
      return () => {
        disposed = true;
        player.current?.dispose();
        player.current = null;
      };
    }, [scene, motion]);
    const items = scene?.states?.[0]?.objects || [];
    const objectNodes = items.map(item => React.createElement("div", {
      key: item.id,
      className: "scene-object",
      "data-anchor": item.anchor,
      ref: element => { if (element) objects.current[item.id] = element; else delete objects.current[item.id]; },
    }, item.anchor));
    const action = (id, text, callback, pressed) => React.createElement("button", {
      key: id,
      type: "button",
      "aria-pressed": pressed,
      onClick: callback,
    }, text);
    return React.createElement("section", {className: "xenia-react-scene", "aria-label": "Explanatory scene", "data-scene-state": state},
      React.createElement("nav", {"aria-label": "Scene controls"},
        action("previous", "Previous", () => player.current?.previous()),
        action("next", "Next", () => player.current?.next()),
        action("play", "Play", () => player.current?.autoplay()),
        action("reduced", "Use reduced motion", () => setMotion(value => !value), motion),
      ),
      React.createElement("p", {"aria-live": "polite"}, "State: " + state),
      React.createElement("div", {className: "xenia-react-scene-stage", ref: stage, tabIndex: 0}, objectNodes),
    );
  };
}
