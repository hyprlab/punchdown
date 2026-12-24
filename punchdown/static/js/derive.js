/* What a field most likely says, made from the rest of the form: a hostname
 * from the name, an admin page from the address, a gateway from the subnet. */
const V4 = /^\d+\.\d+\.\d+\.\d+/;

function facts(form, pop) {
  const value = (name) => form.querySelector(`[name="${name}"]`)?.value.trim() ?? "";
  const all = (name) => [...form.querySelectorAll(`[data-name="${name}"]`)].map((input) => input.value.trim()).filter(Boolean);
  const name = value("name").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const known = value("details.hostname");
  const named = name ? pop.dataset.domains.split(" ").map((domain) => `${name}.${domain}`) : [];
  return {
    name,
    named,
    hosts: known ? [known] : named,
    ips: all("ip").map((ip) => ip.match(V4)?.[0]).filter(Boolean),
    users: all("username").map((user) => user.split("@")[0]),
    port: value("details.port").match(/\d+/)?.[0] || pop.dataset.webPort,
    vlan: value("details.vlan").match(/\d+/)?.[0],
    net: (value("details.subnet") || value("details.lan")).match(/^(\d+\.\d+\.\d+)\./)?.[1],
  };
}

const of = (value, ...makes) => (value ? makes.map((make) => make(value)) : []);
const MAKE = {
  hostname: ({ name, named }) => (name ? [...named, name] : []),
  url: ({ ips, hosts, port }) => [
    ...ips.slice(0, 2).flatMap((ip) => [...of(port, (at) => `https://${ip}:${at}`, (at) => `http://${ip}:${at}`), `https://${ip}`, `http://${ip}`]),
    ...hosts.slice(0, 2).map((host) => `https://${host}`),
  ],
  ssh: ({ ips, hosts, users }) => [...new Set([...users, "root"])].flatMap((user) => [...ips.slice(0, 1), ...hosts.slice(0, 1)].map((host) => `${user}@${host}`)),
  subnet: ({ vlan }) => (Number(vlan) < 256 ? ["10.0", "192.168", "10.10"].map((start) => `${start}.${vlan}.0/24`) : []),
  gateway: ({ net }) => of(net, (at) => `${at}.1`, (at) => `${at}.254`),
  dhcp: ({ net }) => of(net, (at) => `${at}.100 to ${at}.199`, (at) => `${at}.50 to ${at}.254`, () => "None"),
  config: ({ name }) => of(name, (at) => `/opt/${at}/config`, (at) => `/etc/${at}`, (at) => `/srv/${at}/config`, (at) => `/mnt/user/appdata/${at}`),
  data: ({ name }) => of(name, (at) => `/opt/${at}/data`, (at) => `/srv/${at}`, (at) => `/var/lib/${at}`, (at) => `/mnt/${at}`),
  compose: ({ name }) => of(name, (at) => `/opt/stacks/${at}/compose.yaml`, (at) => `/opt/${at}/docker-compose.yml`, (at) => `/srv/${at}/compose.yaml`),
  path: ({ name }) => of(name, (at) => `/usr/local/bin/${at}.sh`, (at) => `/opt/scripts/${at}.sh`, (at) => `/etc/letsencrypt/live/${at}`),
};

export const derived = (form, pop) => (pop.dataset.derive ? MAKE[pop.dataset.derive](facts(form, pop)) : []);
